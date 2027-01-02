from __future__ import annotations


__all__ = [
    'VersionManagerError',
    'VersionNotFoundError',
    'VersionDownloadError',
    'VersionDownloadInProgressError',
    'VersionInstallError',
    'LauncherOutdatedError',
    'ReleasesError',
    'ReleasesFileError',
    'InvalidReleasesFileError',
    'ReleaseManifestNotFoundError',
    'ReleaseEntrypointNotFoundError',
    'ReleaseNotInstalledError',
]

from typing import TYPE_CHECKING

from packaging.version import Version

from conclave.platform.i18n import i
from conclave.platform.exceptions import PlatformError


if TYPE_CHECKING:
    from pathlib import Path


class ReleasesError(PlatformError):
    pass


class ReleasesFileError(ReleasesError):
    """Raised when a file in the releases directory cannot be read, written or deleted.

    :param path: Path to the file.
    :param msg: Error message.
    """

    def __init__(self, path: Path, msg: str) -> None:
        self.path = path
        super().__init__(msg)


class InvalidReleasesFileError(ReleasesFileError):
    """Raised when the content of a file in the releases directory is invalid."""


class ReleaseManifestNotFoundError(ReleasesFileError, FileNotFoundError):
    """Raised when the release manifest file is not found."""


class ReleaseEntrypointNotFoundError(ReleasesFileError, FileNotFoundError):
    """Raised when the release entry point file is not found."""


class ReleaseNotInstalledError(ReleasesError):
    """Raised when the operation requires an installed release, but it is not installed."""


class VersionManagerError(PlatformError):
    pass


class VersionNotFoundError(VersionManagerError):
    def __init__(self, version: Version, msg: str | None = None) -> None:
        self.version = version
        super().__init__(
            msg
            if msg is not None
            else i(
                'app-versions_manager-not_found_error',
                f'Version {self.version} not found.',
                {'version': str(self.version)},
            ),
        )


class VersionDownloadError(VersionManagerError):
    def __init__(self, version: Version, msg: str | None = None) -> None:
        self.version = version
        super().__init__(
            msg
            if msg is not None
            else i(
                'app-versions_manager-download_error',
                f'An unexpected error occurred while downloading version {self.version}.',
                {'version': str(self.version)},
            ),
        )


class VersionDownloadInProgressError(VersionManagerError):
    def __init__(self, path: Path, msg: str | None = None) -> None:
        self.path = path
        super().__init__(
            msg
            if msg is not None
            else i(
                'app-versions_manager-download_in_progress_error',
                'File {path} is already being downloaded.',
                {'path': str(self.path)},
            ),
        )


class VersionInstallError(VersionManagerError):
    def __init__(self, version: Version, msg: str | None = None) -> None:
        self.version = version
        super().__init__(
            msg
            if msg is not None
            else i(
                'app-versions_manager-install_error',
                f'An unexpected error occurred while installing version {self.version}.',
                {'version': str(self.version)},
            ),
        )


class LauncherOutdatedError(VersionInstallError):
    """The release requires a newer launcher protocol than the installed launcher implements."""

    def __init__(
        self,
        version: Version,
        required_protocol: int,
        launcher_protocol: int,
        msg: str | None = None,
    ) -> None:
        self.required_protocol = required_protocol
        self.launcher_protocol = launcher_protocol
        super().__init__(
            version,
            msg
            if msg is not None
            else i(
                'app-versions_manager-launcher_outdated_error',
                f'Version {version} requires a newer launcher '
                f'(protocol {required_protocol}, installed {launcher_protocol}). '
                f'Update the launcher manually.',
                {
                    'version': str(version),
                    'required_protocol': required_protocol,
                    'launcher_protocol': launcher_protocol,
                },
            ),
        )
