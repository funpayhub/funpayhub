from __future__ import annotations


__all__ = ['PypiPluginRepository']

from typing import Final
from html.parser import HTMLParser
from urllib.parse import unquote, urljoin, urlsplit
from collections.abc import Mapping

import aiohttp
from packaging.utils import InvalidSdistFilename, canonicalize_name, parse_sdist_filename
from packaging.version import Version

from .base import PluginRepository
from ..info import PluginRelease
from ..installer import PluginInstaller, UrlPluginInstaller
from ..exceptions import PluginRepositoryError


_TIMEOUT: Final = 30
_HEADERS: Final = {'User-Agent': 'hubplatform', 'Accept': 'text/html'}
_HASH_PREFIX: Final = 'sha256='


class PypiPluginRepository(PluginRepository):
    """Finds plugins on a PyPI-compatible server, for example pypiserver.

    The repository uses only sdists. The server must add SHA-256 to their links.

    :param name: Repository name for the user.
    :param url: Link to the simple index, for example ``https://example.com/simple/``.
    :param headers: Headers for all requests to this server, for example with a token.
    :param allow_http: Allow links without encryption.
    :param timeout: Time limit for one index page, in seconds.
    :raises ValueError: If the link is not valid or its scheme is not allowed.
    """

    def __init__(
        self,
        name: str,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,
        allow_http: bool = False,
        timeout: float = _TIMEOUT,
    ) -> None:
        super().__init__(name)
        scheme = urlsplit(url).scheme
        if scheme != 'https' and not (allow_http and scheme == 'http'):
            raise ValueError(f'Links with {scheme!r} are not allowed.')
        self._url = url.rstrip('/') + '/'
        self._headers = headers
        self._allow_http = allow_http
        self._timeout = aiohttp.ClientTimeout(total=timeout)

    async def get_packages(self) -> list[str]:
        links = await self._get_links(self._url)
        if links is None:
            raise PluginRepositoryError(self.name, f'There is no index at {self._url}.')
        return sorted({canonicalize_name(_get_last_part(i)) for i in links})

    async def get_versions(self, package: str) -> list[PluginRelease]:
        package = canonicalize_name(package)
        releases: dict[Version, PluginRelease] = {}
        for link in await self._get_links(f'{self._url}{package}/') or ():
            file = _get_last_part(link)
            try:
                file_package, version = parse_sdist_filename(file)
            except InvalidSdistFilename:
                continue
            if file_package != package:
                continue

            url, _, digest = link.partition('#')
            if not digest.startswith(_HASH_PREFIX):
                raise PluginRepositoryError(self.name, f'The link to {file} has no SHA-256.')
            sha256 = digest.removeprefix(_HASH_PREFIX)
            releases.setdefault(version, PluginRelease(package, version, url, sha256))
        return [releases[i] for i in sorted(releases, reverse=True)]

    def get_installer(self, release: PluginRelease) -> PluginInstaller:
        # The headers can hold a token for this server only.
        same_server = urlsplit(release.url)[:2] == urlsplit(self._url)[:2]
        return UrlPluginInstaller(
            release.url,
            headers=self._headers if same_server else None,
            allow_http=self._allow_http,
            sha256=release.sha256,
        )

    async def _get_links(self, url: str) -> list[str] | None:
        """Return all links from an index page, or ``None`` if the page does not exist."""
        try:
            async with (
                aiohttp.ClientSession(headers=_HEADERS, timeout=self._timeout) as s,
                # pypiserver can redirect to pypi.org if it does not have the package.
                s.get(url, headers=self._headers, allow_redirects=False) as response,
            ):
                if response.status == 404:
                    return None
                if response.status != 200:
                    raise PluginRepositoryError(
                        self.name, f'The server returned status {response.status} for {url}.'
                    )
                parser = _LinksParser()
                parser.feed(await response.text())
                parser.close()
            return [urljoin(url, i) for i in parser.links]
        except PluginRepositoryError:
            raise
        except TimeoutError as e:
            raise PluginRepositoryError(self.name, 'The request timed out.') from e
        except Exception as e:
            raise PluginRepositoryError(self.name, str(e)) from e


class _LinksParser(HTMLParser):
    """Collects the links from an HTML page."""

    def __init__(self) -> None:
        super().__init__()
        self.links: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        href = dict(attrs).get('href')
        if tag == 'a' and href:
            self.links.append(href)


def _get_last_part(url: str) -> str:
    """Return the last part of the URL path: a package name or a file name."""
    return unquote(urlsplit(url).path).rstrip('/').rpartition('/')[2]
