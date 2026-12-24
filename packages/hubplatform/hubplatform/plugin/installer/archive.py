from __future__ import annotations


__all__ = ['ArchivePluginInstaller', 'ZipPluginInstaller', 'TarGzPluginInstaller']

import gzip
import stat
import ntpath
import tarfile
import zipfile
from typing import IO, Final
from abc import ABC, abstractmethod
from pathlib import Path, PurePosixPath

from .base import PluginInstaller
from ..utils import run_in_thread
from ..manifest import MANIFEST_NAME
from ..exceptions import PluginInstallationError


_MAX_UNPACKED_SIZE: Final = 200 * 1024 * 1024
_MAX_FILES: Final = 10_000
_CHUNK_SIZE: Final = 64 * 1024


class ArchivePluginInstaller(PluginInstaller, ABC):
    """Unpacks a plugin from an archive.

    The plugin must be at the top of the archive or in its only top folder.

    :param archive: Path to the archive.
    """

    def __init__(self, archive: str | Path) -> None:
        self._archive = Path(archive)

    async def unpack(self, destination: Path) -> Path:
        return await run_in_thread(self._unpack_to, destination)

    def _unpack_to(self, destination: Path) -> Path:
        try:
            self._unpack(_Unpacker(destination))
            return _find_root(destination)
        except Exception as e:
            raise PluginInstallationError(f'Unable to unpack {self._archive.name}.') from e

    @abstractmethod
    def _unpack(self, unpacker: _Unpacker) -> None:
        """Pass all files of the archive to ``unpacker``.

        :raises Exception: If the archive is damaged or contains a link or a special file.
        """


class ZipPluginInstaller(ArchivePluginInstaller):
    """Unpacks a plugin from a ``.zip`` file."""

    def _unpack(self, unpacker: _Unpacker) -> None:
        with zipfile.ZipFile(self._archive) as archive:
            for i in archive.infolist():
                if i.is_dir():
                    continue
                # Some programs do not save the file type.
                if stat.S_IFMT(i.external_attr >> 16) not in (0, stat.S_IFREG):
                    raise ValueError(f'{i.filename!r} is not a regular file.')
                with archive.open(i) as src:
                    unpacker.add(i.filename, src)


class TarGzPluginInstaller(ArchivePluginInstaller):
    """Unpacks a plugin from a ``.tar.gz`` file, for example an sdist.

    :param archive: Path to the archive.
    """

    def _unpack(self, unpacker: _Unpacker) -> None:
        with _LimitedGzipFile(self._archive) as file:
            with tarfile.open(fileobj=file, mode='r|') as archive:
                for i in archive:
                    if i.isdir():
                        continue
                    src = archive.extractfile(i) if i.isreg() else None
                    if src is None:
                        raise ValueError(f'{i.name!r} is not a regular file.')
                    with src:
                        unpacker.add(i.name, src)

            # gzip compares the checksum only at the end of the file.
            while file.read(_CHUNK_SIZE):
                pass


class _Unpacker:
    """Writes files from an untrusted archive into a folder.

    :param target: Folder for the files.
    """

    def __init__(self, target: Path) -> None:
        self._target = target
        self._files = 0
        self._size = 0

    def add(self, name: str, src: IO[bytes]) -> None:
        """Write one file.

        :param name: File path in the archive.
        :param src: File content.
        :raises ValueError: If the path is not safe or the archive is too large.
        """
        self._files += 1
        if self._files > _MAX_FILES:
            raise ValueError(f'The archive has more than {_MAX_FILES} files.')

        parts = PurePosixPath(name).parts
        # Windows rules apply on all systems, so that a plugin installs everywhere.
        if not parts or not all(_is_safe_name(i) for i in parts):
            raise ValueError(f'The archive contains an unsafe path: {name!r}.')

        path = self._target.joinpath(*parts)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as dst:
            while chunk := src.read(_CHUNK_SIZE):
                self._size += len(chunk)
                if self._size > _MAX_UNPACKED_SIZE:
                    raise ValueError(
                        f'The archive is larger than {_MAX_UNPACKED_SIZE} bytes when unpacked.'
                    )
                dst.write(chunk)


class _LimitedGzipFile(gzip.GzipFile):
    """Limits the size of unpacked data, including the headers inside the archive."""

    _size = 0

    def read(self, size: int | None = -1) -> bytes:
        data = super().read(size)
        self._size += len(data)
        if self._size > _MAX_UNPACKED_SIZE:
            raise ValueError(
                f'The archive is larger than {_MAX_UNPACKED_SIZE} bytes when unpacked.'
            )
        return data


def _is_safe_name(name: str) -> bool:
    # `isreserved` removes slashes and drives before the check.
    return name != '..' and not any(i in name for i in '/\\:') and not ntpath.isreserved(name)


def _find_root(files: Path) -> Path:
    """Return the folder with the manifest."""
    if (files / MANIFEST_NAME).is_file():
        return files
    items = list(files.iterdir())
    if len(items) == 1 and (items[0] / MANIFEST_NAME).is_file():
        return items[0]
    raise ValueError(f'The archive has no {MANIFEST_NAME} at the top or in its only top folder.')
