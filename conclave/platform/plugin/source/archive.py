from __future__ import annotations


__all__ = ['ArchivePluginSource', 'ZipPluginSource', 'TarGzPluginSource']

import gzip
import stat
import ntpath
import secrets
import tarfile
import zipfile
from typing import IO, Final
from abc import ABC, abstractmethod
from pathlib import Path, PurePosixPath

from conclave.platform.i18n import i
from conclave.platform.logging.loggers import plugin as plugin_loggers
from conclave.platform.updates.releases import replace_with_retry

from .base import PluginSource
from ..utils import run_in_thread
from ..manifest import MANIFEST_NAME


logger: Final = plugin_loggers.installer

_MAX_UNPACKED_SIZE: Final = 200 * 1024 * 1024
_MAX_FILES: Final = 10_000
_CHUNK_SIZE: Final = 64 * 1024


class ArchivePluginSource(PluginSource, ABC):
    """Unpacks a plugin from an archive.

    The plugin must be at the top of the archive or in its only top folder.

    :param archive: Path to the archive, or a binary file with the archive.
        The source does not close this file.
    """

    def __init__(self, archive: str | Path | IO[bytes]) -> None:
        self._archive = Path(archive) if isinstance(archive, str) else archive

    async def _fetch(self, destination: Path) -> None:
        await run_in_thread(self._unpack_to, destination)

    def _unpack_to(self, destination: Path) -> None:
        unpacker = _Unpacker(destination)
        if isinstance(self._archive, Path):
            with self._archive.open('rb') as file:
                self._unpack(file, unpacker)
        else:
            self._unpack(self._archive, unpacker)
        logger.debug(
            i('app-plugins-logs-unpacked', 'Unpacked files: %d, bytes: %d.'),
            unpacker.files,
            unpacker.size,
        )
        _remove_top_folder(destination)

    @abstractmethod
    def _unpack(self, file: IO[bytes], unpacker: _Unpacker) -> None:
        """Pass all files of the archive to ``unpacker``.

        :param file: File with the archive.
        :param unpacker: Writer for the files.
        :raises Exception: If the archive is damaged or contains a link or a special file.
        """


class ZipPluginSource(ArchivePluginSource):
    """Unpacks a plugin from a ``.zip`` file."""

    def _unpack(self, file: IO[bytes], unpacker: _Unpacker) -> None:
        with zipfile.ZipFile(file) as archive:
            for info in archive.infolist():
                if info.is_dir():
                    continue
                # Some programs do not save the file type.
                if stat.S_IFMT(info.external_attr >> 16) not in (0, stat.S_IFREG):
                    raise ValueError(f'{info.filename!r} is not a regular file.')
                with archive.open(info) as src:
                    unpacker.add(info.filename, src)


class TarGzPluginSource(ArchivePluginSource):
    """Unpacks a plugin from a ``.tar.gz`` file, for example an sdist."""

    def _unpack(self, file: IO[bytes], unpacker: _Unpacker) -> None:
        with _LimitedGzipFile(fileobj=file, mode='rb') as unzipped:
            with tarfile.open(fileobj=unzipped, mode='r|') as archive:
                for info in archive:
                    if info.isdir():
                        continue
                    src = archive.extractfile(info) if info.isreg() else None
                    if src is None:
                        raise ValueError(f'{info.name!r} is not a regular file.')
                    with src:
                        unpacker.add(info.name, src)

            # gzip compares the checksum only at the end of the file.
            while unzipped.read(_CHUNK_SIZE):
                pass


class _Unpacker:
    """Writes files from an untrusted archive into a folder.

    :param target: Folder for the files.
    """

    def __init__(self, target: Path) -> None:
        self._target = target
        self.files = 0
        self.size = 0

    def add(self, name: str, src: IO[bytes]) -> None:
        """Write one file.

        :param name: File path in the archive.
        :param src: File content.
        :raises ValueError: If the path is not safe or the archive is too large.
        """
        self.files += 1
        if self.files > _MAX_FILES:
            raise ValueError(f'The archive has more than {_MAX_FILES} files.')

        parts = PurePosixPath(name).parts
        # Windows rules apply on all systems, so that a plugin installs everywhere.
        if not parts or not all(_is_safe_name(i) for i in parts):
            raise ValueError(f'The archive contains an unsafe path: {name!r}.')

        path = self._target.joinpath(*parts)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as dst:
            while chunk := src.read(_CHUNK_SIZE):
                self.size += len(chunk)
                if self.size > _MAX_UNPACKED_SIZE:
                    raise ValueError(
                        f'The archive is larger than {_MAX_UNPACKED_SIZE} bytes when unpacked.',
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
                f'The archive is larger than {_MAX_UNPACKED_SIZE} bytes when unpacked.',
            )
        return data


def _is_safe_name(name: str) -> bool:
    # `isreserved` removes slashes and drives before the check.
    return name != '..' and not any(i in name for i in '/\\:') and not ntpath.isreserved(name)


def _remove_top_folder(files: Path) -> None:
    """Move the plugin from the only top folder into ``files``.

    If the manifest is already in ``files``, nothing changes.

    :raises ValueError: If there is no manifest.
    """
    if (files / MANIFEST_NAME).is_file():
        return
    items = list(files.iterdir())
    if len(items) != 1 or not (items[0] / MANIFEST_NAME).is_file():
        raise ValueError(
            f'The archive has no {MANIFEST_NAME} at the top or in its only top folder.',
        )
    # The plugin can contain an item with the same name as the top folder.
    top = files / secrets.token_hex(16)
    replace_with_retry(items[0], top)
    for item in list(top.iterdir()):
        replace_with_retry(item, files / item.name)
    top.rmdir()
