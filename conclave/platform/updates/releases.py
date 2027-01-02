from __future__ import annotations


__all__ = [
    'ReleaseManifest',
    'ReleasesFile',
    'LauncherState',
    'UpdateResult',
    'UpdateRequest',
    'InstalledMarker',
    'Releases',
    'write_json_atomic',
]

import json
import time
import shutil
import secrets
import tomllib
from typing import Any, Self, Literal, ClassVar, Annotated
from pathlib import Path

from pydantic import Field, BaseModel, ConfigDict, BeforeValidator, PlainSerializer, ValidationError
from packaging.version import Version, InvalidVersion
from .exceptions import (
    ReleasesFileError,
    InvalidReleasesFileError,
    ReleaseNotInstalledError,
    ReleaseManifestNotFoundError,
    ReleaseEntrypointNotFoundError,
)

from conclave.platform.core.utils import retry_on_lock, replace_with_retry
from conclave.platform.logging.loggers import updates as updates_loggers

logger = updates_loggers.releases


VERSION_TYPE = Annotated[
    Version,
    BeforeValidator(lambda v: v if isinstance(v, Version) else Version(v)),
    PlainSerializer(lambda v: str(v), return_type=str, when_used='json-unless-none'),
]


class ReleaseManifest(BaseModel):
    """Conclave release info from ``pyproject.toml``.

    Non-standard fields are stored in the ``tool.conclave.release`` section.
    """
    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)
    FILENAME: ClassVar[str] = 'pyproject.toml'

    version: VERSION_TYPE
    """Release version in PEP440 format."""

    entrypoint: str
    """Conclave entrypoint."""

    launcher_protocol: int = Field(default=1, ge=1)
    """Version of the launcher protocol."""

    def model_post_init(self, context: Any, /) -> None:
        entry_path = Path(self.entrypoint)
        if entry_path.is_absolute() or '..' in entry_path.parts:
            raise ValueError('Invalid entry point.')

    @classmethod
    def from_pyproject(cls, path: Path | str) -> ReleaseManifest:
        """Reads Conclave release manifest from pyproject file.

        This method can block the event loop, so async code should call it through
        :func:`asyncio.to_thread`.

        :param path: Path to pyproject file or to directory where it is located.
        :returns: Conclave release manifest.

        :raises ~conclave.platform.updates.exceptions.ReleaseManifestNotFoundError: If the file
            was not found.
        :raises ~conclave.platform.updates.exceptions.InvalidReleasesFileError: If the manifest
            is invalid.
        :raises ~conclave.platform.updates.exceptions.ReleaseEntrypointNotFoundError: If the release
            entrypoint does not exist.
        :raises ~conclave.platform.updates.exceptions.ReleasesFileError: If the file
            cannot be read.
        """
        path = Path(path)
        if path.name != cls.FILENAME:
            path = path / cls.FILENAME
        try:
            text = retry_on_lock(lambda: path.read_text(encoding='utf-8'))
            data = tomllib.loads(text)
        except FileNotFoundError:
            raise ReleaseManifestNotFoundError(
                path,
                f'Release manifest {path} does not exist.',
            ) from None
        except (tomllib.TOMLDecodeError, UnicodeDecodeError) as e:
            raise InvalidReleasesFileError(
                path,
                f'Release manifest {path} is invalid: {e}.',
            ) from e
        except OSError as e:
            raise ReleasesFileError(
                path,
                f'Unable to read release manifest {path}: {e}.',
            ) from e

        try:
            release = data.get('tool', {}).get('conclave', {}).get('release', {})
            manifest = cls(
                version=data.get('project', {}).get('version'),
                entrypoint=release.get('entrypoint', 'app.py'),
                launcher_protocol=release.get('launcher-protocol', 1),
            )
        except (ValidationError, AttributeError, TypeError) as e:
            raise InvalidReleasesFileError(
                path,
                f'Release manifest {path} is invalid: {e}.',
            ) from e

        entrypoint = path.parent / manifest.entrypoint
        if not entrypoint.is_file():
            raise ReleaseEntrypointNotFoundError(
                entrypoint,
                f'Release entrypoint {entrypoint} does not exist.',
            )
        return manifest


class ReleasesFile(BaseModel):
    """Base class for JSON files of the releases directory."""

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    @classmethod
    def from_file(cls, path: Path) -> Self | None:
        """Reads the file.

        This method can block the event loop, so async code should call it through
        :func:`asyncio.to_thread`.

        :param path: Path to the file.
        :return: Content of the file or ``None`` if the file was not found.

        :raises ~conclave.platform.updates.exceptions.InvalidReleasesFileError: If the file
            is invalid.
        :raises ~conclave.platform.updates.exceptions.ReleasesFileError: If the file cannot be
            read.
        """
        try:
            text = retry_on_lock(lambda: path.read_text(encoding='utf-8'))
            return cls.model_validate(json.loads(text))
        except FileNotFoundError:
            return None
        except OSError as e:
            raise ReleasesFileError(path, f'Unable to read {path}: {e}.') from e
        except (ValueError, TypeError) as e:
            raise InvalidReleasesFileError(path, f'File {path} is invalid: {e}.') from e

    def to_file(self, path: Path) -> None:
        """Writes the file. An existing file is replaced.

        This method can block the event loop, so async code should call it through
        :func:`asyncio.to_thread`.

        :param path: Path to the file.

        :raises ~conclave.platform.updates.exceptions.ReleasesFileError: If the file cannot be
            written.
        """
        try:
            write_json_atomic(path, self.model_dump(mode='json'))
        except OSError as e:
            raise ReleasesFileError(path, f'Unable to write {path}: {e}.') from e


class LauncherState(ReleasesFile):
    """Launcher state: current and previous releases and the progress of the last switch.

    The app only reads it, the launcher changes it.
    """

    current_version: VERSION_TYPE
    """Version of the release that the launcher starts."""

    is_pending: bool = False
    """Whether the current release has not yet started successfully after the switch to it."""

    run_attempts: int = 0
    """Number of failed starts of the current release after the switch to it."""

    previous_version: VERSION_TYPE | None = None
    """Version of the release to roll back to, if there is one."""

    failed_versions: tuple[VERSION_TYPE, ...] = ()
    """Versions of the releases that failed to start and were rolled back."""


class UpdateResult(ReleasesFile):
    """Result of the last switch to another release.

    The launcher writes it, the app reads it after the start.
    """

    version: VERSION_TYPE
    """Version the launcher tried to switch to."""

    status: Literal['updated', 'rolled_back', 'failed']
    """Outcome of the switch."""

    previous_version: VERSION_TYPE | None = None
    """Version the launcher tried to switch from, if any."""

    message: str | None = None
    """Reason why the switch was not successful, if it was not."""


class UpdateRequest(ReleasesFile):
    """Request for launcher to switch to another installed release.

    The app writes it, the launcher reads it and switches the release.
    """

    schema_version: Literal[1] = Field(default=1)
    """Version of the file format."""

    version: VERSION_TYPE
    """Version to switch to."""


class InstalledMarker(ReleasesFile):
    """Marker file of a fully installed release.

    Releases without this file are treated as not installed.
    """

    schema_version: Literal[1] = Field(default=1)
    """Version of the file format."""

    version: VERSION_TYPE
    """Installed version."""

    sha256: str | None = None
    """SHA-256 of the release archive, if known."""

    installed_at: int = Field(default_factory=lambda: int(time.time()))
    """Installation time as a Unix timestamp in seconds."""


class Releases:
    """Interface to the releases directory.

    The directory contains a subdirectory for each release, named after its version, and the files
    that the app and the launcher use to exchange data.

    This class does not install releases and does not switch between them: the first is done by
    :class:`~conclave.platform.updates.installer.ReleaseInstaller`, the second by the launcher.

    :param path: Path to the releases directory.
    """

    LAUNCHER_STATE_FILE = '.launcher_state'
    UPDATE_INFO_FILE = '.update_info'
    UPDATE_RESULT_FILE = '.update_result'
    DOWNLOADS_DIR = '.downloads'
    MARKER_FILE = '.installed'
    VENV_DIR = '.venv'
    TEMP_PREFIX = '.tmp-'

    def __init__(self, path: str | Path = './releases') -> None:
        self._path = Path(path).expanduser().resolve()

    @property
    def path(self) -> Path:
        """Path to the releases directory."""
        return self._path

    @property
    def downloads_dir(self) -> Path:
        """Path to the downloads directory."""
        return self._path / self.DOWNLOADS_DIR

    def release_dir(self, version: Version) -> Path:
        """Path to the directory of a specific release.

        :param version: Release version.
        """
        return self._path / str(version)

    def venv_dir(self, version: Version) -> Path:
        """Path to the virtual environment directory of a specific release.

        :param version: Release version.
        """
        return self.release_dir(version) / self.VENV_DIR

    def is_installed(self, version: Version) -> bool:
        """Whether the release is marked as installed.

        :param version: Release version.
        """
        return (self.release_dir(version) / self.MARKER_FILE).is_file()

    def installed(self) -> tuple[Version, ...]:
        """Returns a tuple of versions of all installed releases."""
        result: list[Version] = []
        if not self._path.is_dir():
            return ()
        for i in self._path.iterdir():
            if self.is_version_name(i) and self.is_installed(Version(i.name)):
                result.append(Version(i.name))
        return tuple(sorted(result, reverse=True))

    def mark_installed(self, version: Version, sha256: str | None) -> None:
        """Marks the release as installed.

        This method can block the event loop, so async code should call it through
        :func:`asyncio.to_thread`.

        :param version: Release version.
        :param sha256: SHA-256 of the release archive, if known.

        :raises ~conclave.platform.updates.exceptions.ReleasesFileError: If the marker file
            cannot be written.
        """
        marker = InstalledMarker(version=version, sha256=sha256)
        marker.to_file(self.release_dir(version) / self.MARKER_FILE)

    def temp_dir(self, version: Version) -> Path:
        """Returns the path to a temporary directory for the release.

        This method does not create or delete the directory: the caller must do it.

        :param version: Release version.
        """
        return self._path / f'{self.TEMP_PREFIX}{version}-{secrets.token_hex(8)}'

    def get_launcher_state(self) -> LauncherState | None:
        """Returns the launcher state or ``None`` if the state file was not found.

        This method can block the event loop, so async code should call it through
        :func:`asyncio.to_thread`.

        :raises ~conclave.platform.updates.exceptions.InvalidReleasesFileError: If the state file
            is invalid.
        :raises ~conclave.platform.updates.exceptions.ReleasesFileError: If the state file
            cannot be read.
        """
        return LauncherState.from_file(self._path / self.LAUNCHER_STATE_FILE)

    def get_update_request(self) -> UpdateRequest | None:
        """Returns the update request or ``None`` if the request file was not found.

        This method can block the event loop, so async code should call it through
        :func:`asyncio.to_thread`.

        :raises ~conclave.platform.updates.exceptions.InvalidReleasesFileError: If the request file
            is invalid.
        :raises ~conclave.platform.updates.exceptions.ReleasesFileError: If the request file
            cannot be read.
        """
        return UpdateRequest.from_file(self._path / self.UPDATE_INFO_FILE)

    def request_update(self, version: Version) -> UpdateRequest:
        """Creates a file with an update request for the launcher.

        This method can block the event loop, so async code should call it through
        :func:`asyncio.to_thread`.

        :param version: Release version to switch to.
        :return: Created :class:`~conclave.platform.updates.releases.UpdateRequest`.

        :raises ~conclave.platform.updates.exceptions.ReleaseNotInstalledError: If the release
            is not marked as installed.
        :raises ~conclave.platform.updates.exceptions.ReleasesFileError: If the request file
            cannot be written.
        """
        if not self.is_installed(version):
            raise ReleaseNotInstalledError(f'Release {version} is not installed.')

        request = UpdateRequest(version=version)
        request.to_file(self._path / self.UPDATE_INFO_FILE)
        return request

    def revoke_update_request(self) -> None:
        """Removes a file with an update request for the launcher, if exists.

        This method can block the event loop, so async code should call it through
        :func:`asyncio.to_thread`.

        :raises ~conclave.platform.updates.exceptions.ReleasesFileError: If the request file
            cannot be deleted.
        """
        _delete_file(self._path / self.UPDATE_INFO_FILE)

    def pop_update_result(self) -> UpdateResult | None:
        """Returns the update result left by the launcher and deletes its file.

        Returns ``None`` if there is no result. An invalid file is deleted too.
        If a valid file cannot be deleted, the result is still returned.

        This method can block the event loop, so async code should call it through
        :func:`asyncio.to_thread`.

        :raises ~conclave.platform.updates.exceptions.InvalidReleasesFileError: If the result file
            is invalid.
        :raises ~conclave.platform.updates.exceptions.ReleasesFileError: If the result file
            cannot be read, or it is invalid and cannot be deleted.
        """
        path = self._path / self.UPDATE_RESULT_FILE
        try:
            result = UpdateResult.from_file(path)
        except InvalidReleasesFileError:
            _delete_file(path)
            raise

        try:
            _delete_file(path)
        except ReleasesFileError:
            logger.warning('Unable to delete %s.', path, exc_info=True)
        return result

    def remove_leftovers(self) -> None:
        """Removes all temp directories and releases, that are not marked as installed.

        This method can block the event loop, so async code should call it through
        :func:`asyncio.to_thread`.
        """
        if not self.path.is_dir():
            return
        for i in self.path.iterdir():
            if i.is_symlink() or i.is_junction() or not i.is_dir():
                continue
            if i.name.startswith(self.TEMP_PREFIX) or (
                self.is_version_name(i) and not (i / self.MARKER_FILE).exists()
            ):
                shutil.rmtree(i, ignore_errors=True)

    @classmethod
    def is_version_name(cls, name: str | Path) -> bool:
        if isinstance(name, Path):
            name = name.name

        try:
            return str(Version(name)) == name
        except InvalidVersion:
            return False


def _delete_file(path: Path) -> None:
    try:
        retry_on_lock(lambda: path.unlink(missing_ok=True))
    except OSError as e:
        raise ReleasesFileError(path, f'Unable to delete {path}: {e}.') from e


def write_json_atomic(path: Path, data: Any) -> None:
    """Writes the data to a JSON file. An existing file is replaced.

    This function can block the event loop, so async code should call it through
    :func:`asyncio.to_thread`.

    :param path: Path to the file.
    :param data: Data to write.
    """
    temp = path.with_name(f'{path.name}.{secrets.token_hex(8)}.tmp')
    try:
        temp.write_text(json.dumps(data, indent=2), encoding='utf-8')
        replace_with_retry(temp, path)
    finally:
        temp.unlink(missing_ok=True)


