from __future__ import annotations


__all__ = ['UrlPluginSource']

from typing import IO, Final
from hashlib import sha256 as new_sha256
from pathlib import Path
from tempfile import TemporaryFile
from urllib.parse import unquote, urlsplit
from collections.abc import Mapping

import aiohttp

from conclave.platform.i18n import I18nString
from conclave.platform.logging.loggers import plugin as plugin_loggers

from .base import PluginSource
from .archive import ZipPluginSource, TarGzPluginSource, ArchivePluginSource
from ..exceptions import PluginFetchError, PluginInstallationError


logger: Final = plugin_loggers.installer

_MAX_SIZE: Final = 100 * 1024 * 1024
_TIMEOUT: Final = 10 * 60
_CHUNK_SIZE: Final = 64 * 1024
# The archive must stay as it is on the server.
_HEADERS: Final = {'User-Agent': 'hubplatform', 'Accept-Encoding': 'identity'}

_SOURCES: Final[dict[str, type[ArchivePluginSource]]] = {
    '.zip': ZipPluginSource,
    '.tar.gz': TarGzPluginSource,
}


class UrlPluginSource(PluginSource):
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

    async def _fetch(self, destination: Path) -> None:
        # The system deletes this file when it is closed.
        with TemporaryFile() as archive:
            try:
                source = await self._download(archive)
            except TimeoutError as e:
                raise PluginFetchError('The plugin download timed out.') from e

            archive.seek(0)
            await source(archive).fetch(destination)

    async def _download(self, archive: IO[bytes]) -> type[ArchivePluginSource]:
        """Download the file to ``archive`` and return the source for its type."""
        # Other parts of the link can contain a password or a token.
        logger.debug(
            I18nString('platform-plugins-logs-downloading', 'Downloading a plugin from %s...'),
            urlsplit(self._url).hostname,
        )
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

            source = _find_source(self._url) or _find_source(str(response.url))
            if source is None:
                raise PluginFetchError(
                    f'The link must lead to one of these files: {", ".join(_SOURCES)}.',
                )

            size = 0
            digest = new_sha256()
            async for chunk in response.content.iter_chunked(_CHUNK_SIZE):
                size += len(chunk)
                if size > self._max_size:
                    raise PluginFetchError(f'The archive is larger than {self._max_size} bytes.')
                digest.update(chunk)
                archive.write(chunk)

        logger.debug(I18nString('platform-plugins-logs-downloaded', 'Downloaded bytes: %d.'), size)
        if self._sha256 is not None and digest.hexdigest() != self._sha256.lower():
            raise PluginFetchError('The SHA-256 of the archive is not correct.')
        return source

    def _check_scheme(self, scheme: str) -> None:
        if scheme not in self._schemes:
            raise PluginInstallationError(f'Links with {scheme!r} are not allowed.')


def _find_source(url: str) -> type[ArchivePluginSource] | None:
    """Return the source for the file type in the URL path."""
    path = unquote(urlsplit(url).path).lower()
    return next((cls for suffix, cls in _SOURCES.items() if path.endswith(suffix)), None)
