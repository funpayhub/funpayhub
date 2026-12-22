from __future__ import annotations


__all__ = ['UrlPluginInstaller']

from typing import Final
from hashlib import sha256 as new_sha256
from pathlib import Path
from urllib.parse import unquote, urlsplit
from collections.abc import Mapping

import aiohttp

from .base import PluginInstaller
from .archive import ZipPluginInstaller, TarGzPluginInstaller, ArchivePluginInstaller
from ..exceptions import PluginInstallationError


_MAX_SIZE: Final = 100 * 1024 * 1024
_TIMEOUT: Final = 10 * 60
_CHUNK_SIZE: Final = 64 * 1024
# The archive must stay as it is on the server.
_HEADERS: Final = {'User-Agent': 'hubplatform', 'Accept-Encoding': 'identity'}

_INSTALLERS: Final[dict[str, type[ArchivePluginInstaller]]] = {
    '.zip': ZipPluginInstaller,
    '.tar.gz': TarGzPluginInstaller,
}


class UrlPluginInstaller(PluginInstaller):
    """Downloads a ``.zip`` or ``.tar.gz`` file and unpacks a plugin from it.

    :param url: Link to the archive. This link, or the link that it redirects to,
        must end with ``.zip`` or ``.tar.gz``. The query string does not matter.
    :param headers: Headers for the download request, for example with a token.
    :param allow_http: Allow links without encryption.
    :param max_size: Size limit for the archive, in bytes.
    :param timeout: Time limit for the download, in seconds.
    :param sha256: Expected SHA-256 of the archive, in hex. If ``None``, there is no check.
    :raises PluginInstallationError: If the link is not valid or its scheme is not allowed.
    """

    def __init__(
        self,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,
        allow_http: bool = False,
        max_size: int = _MAX_SIZE,
        timeout: float = _TIMEOUT,
        sha256: str | None = None,
    ) -> None:
        self._url = url
        self._headers = headers
        self._schemes = {'https', 'http'} if allow_http else {'https'}
        self._max_size = max_size
        self._sha256 = sha256
        self._timeout = aiohttp.ClientTimeout(total=timeout, sock_connect=30, sock_read=30)

        try:
            scheme = urlsplit(url).scheme
        except ValueError as e:
            raise PluginInstallationError('The link is not valid.') from e
        self._check_scheme(scheme)

    async def unpack(self, destination: Path) -> Path:
        archive = destination / 'archive'
        try:
            installer = await self._download(archive)
        except PluginInstallationError:
            raise
        except TimeoutError as e:
            raise PluginInstallationError('The plugin download timed out.') from e
        except Exception as e:
            raise PluginInstallationError(f'Unable to download the plugin: {e}') from e

        files = destination / 'plugin'
        files.mkdir()
        return await installer(archive).unpack(files)

    async def _download(self, archive: Path) -> type[ArchivePluginInstaller]:
        """Download the file to ``archive`` and return the installer for its type."""
        async with (
            aiohttp.ClientSession(
                headers=_HEADERS,
                timeout=self._timeout,
                raise_for_status=True,
                auto_decompress=False,
            ) as s,
            s.get(self._url, headers=self._headers) as response,
        ):
            for i in (*response.history, response):
                self._check_scheme(i.url.scheme)

            installer = _find_installer(self._url) or _find_installer(str(response.url))
            if installer is None:
                raise PluginInstallationError(
                    f'The link must lead to one of these files: {", ".join(_INSTALLERS)}.'
                )

            size = 0
            digest = new_sha256()
            with archive.open('xb') as file:
                async for chunk in response.content.iter_chunked(_CHUNK_SIZE):
                    size += len(chunk)
                    if size > self._max_size:
                        raise PluginInstallationError(
                            f'The archive is larger than {self._max_size} bytes.'
                        )
                    digest.update(chunk)
                    file.write(chunk)

        if self._sha256 is not None and digest.hexdigest() != self._sha256.lower():
            raise PluginInstallationError('The SHA-256 of the archive is not correct.')
        return installer

    def _check_scheme(self, scheme: str) -> None:
        if scheme not in self._schemes:
            raise PluginInstallationError(f'Links with {scheme!r} are not allowed.')


def _find_installer(url: str) -> type[ArchivePluginInstaller] | None:
    """Return the installer for the file type in the URL path."""
    path = unquote(urlsplit(url).path).lower()
    return next((cls for suffix, cls in _INSTALLERS.items() if path.endswith(suffix)), None)
