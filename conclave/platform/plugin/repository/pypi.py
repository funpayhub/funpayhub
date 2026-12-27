from __future__ import annotations


__all__ = ['PypiPluginsRepository']

from typing import Final
from html.parser import HTMLParser
from urllib.parse import unquote, urljoin, urlsplit
from collections.abc import Mapping

import aiohttp
from pydantic import TypeAdapter
from packaging.utils import InvalidSdistFilename, canonicalize_name, parse_sdist_filename
from packaging.version import Version

from conclave.platform.i18n import I18nString
from conclave.platform.logging.loggers import plugin as plugin_loggers

from .base import PluginRelease, PluginsRepository
from ..source import PluginSource, UrlPluginSource
from ..manifest import PluginManifest
from ..exceptions import PluginsRepositoryError


logger: Final = plugin_loggers.installer

_TIMEOUT: Final = 30
_HEADERS: Final = {'User-Agent': 'hubplatform', 'Accept': 'text/html, */*;q=0.1'}
_HASH_PREFIX: Final = 'sha256='
_NAMES: Final = TypeAdapter(dict[str, str])


class PypiPluginsRepository(PluginsRepository):
    """Finds plugins on a PyPI-compatible server, for example pypiserver.

    The repository uses only sdists. The server must add SHA-256 to their links.
    Names and manifests come from the ``api/`` folder next to the simple index.

    :param name: Repository name for the user.
    :param url: Link to the simple index, for example ``https://example.com/simple/``.
    :param headers: Headers for all requests to this server, for example with a token.
    :param allow_http: Allow links without encryption.
    :param timeout: Time limit for one request, in seconds.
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
        self._api_url = urljoin(self._url, '../api/')
        self._headers = headers
        self._allow_http = allow_http
        self._timeout = aiohttp.ClientTimeout(total=timeout)

    def __repr__(self) -> str:
        scheme, host, path, *_ = urlsplit(self._url)
        url = f'{scheme}://{host.rpartition("@")[2]}{path}'
        return f'{type(self).__name__}(name={self._name!r}, url={url!r})'

    async def get_packages(self) -> list[str]:
        links = await self._get_links(self._url)
        if links is None:
            raise PluginsRepositoryError(self.name, f'There is no index at {self._url}.')
        packages: list[str] = sorted({canonicalize_name(_get_last_part(i)) for i in links})
        logger.debug(
            I18nString(
                'platform-plugins-logs-repository_packages',
                'Repository %s: packages found: %d.',
            ),
            self.name,
            len(packages),
        )
        return packages

    async def get_names(self, packages: list[str]) -> dict[str, str]:
        url = f'{self._api_url}names'
        text = await self._request('POST', url, sorted({canonicalize_name(i) for i in packages}))
        if text is None:
            raise PluginsRepositoryError(self.name, f'There are no plugin names at {url}.')
        try:
            names = _NAMES.validate_json(text)
        except ValueError as e:
            raise PluginsRepositoryError(self.name, f'The plugin names are not valid: {e}') from e
        return {i: names.get(canonicalize_name(i), i) for i in packages}

    async def get_manifest(self, package: str) -> PluginManifest:
        package = canonicalize_name(package)
        text = await self._request('GET', f'{self._api_url}manifest/{package}')
        if text is None:
            raise PluginsRepositoryError(self.name, f'There is no manifest of {package}.')
        try:
            manifest = PluginManifest.model_validate_json(text)
        except Exception as e:
            raise PluginsRepositoryError(
                self.name,
                f'The manifest of {package} is not valid: {e}',
            ) from e
        if manifest.package != package:
            raise PluginsRepositoryError(
                self.name,
                f'The server returned {manifest.package} instead of {package}.',
            )
        return manifest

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
                raise PluginsRepositoryError(self.name, f'The link to {file} has no SHA-256.')
            sha256 = digest.removeprefix(_HASH_PREFIX)
            releases.setdefault(version, PluginRelease(package, version, url, sha256))
        logger.debug(
            I18nString(
                'platform-plugins-logs-repository_versions',
                'Repository %s: versions of %s found: %d.',
            ),
            self.name,
            package,
            len(releases),
        )
        return [releases[i] for i in sorted(releases, reverse=True)]

    def get_source(self, release: PluginRelease) -> PluginSource:
        # The headers can hold a token for this server only.
        same_server = urlsplit(release.url)[:2] == urlsplit(self._url)[:2]
        return UrlPluginSource(
            release.url,
            headers=self._headers if same_server else None,
            allow_http=self._allow_http,
            sha256=release.sha256,
        )

    async def _get_links(self, url: str) -> list[str] | None:
        """Return all links from an index page, or ``None`` if the page does not exist."""
        text = await self._request('GET', url)
        if text is None:
            return None
        parser = _LinksParser()
        parser.feed(text)
        parser.close()
        try:
            return [urljoin(url, i) for i in parser.links]
        except ValueError as e:
            raise PluginsRepositoryError(self.name, f'{url} has an invalid link: {e}') from e

    async def _request(self, method: str, url: str, json: list[str] | None = None) -> str | None:
        """Return the text of the response, or ``None`` if the status is 404."""
        try:
            async with (
                aiohttp.ClientSession(headers=_HEADERS, timeout=self._timeout) as s,
                # pypiserver can redirect to pypi.org if it does not have the package.
                s.request(
                    method,
                    url,
                    json=json,
                    headers=self._headers,
                    allow_redirects=False,
                ) as response,
            ):
                logger.debug(
                    I18nString(
                        'platform-plugins-logs-repository_response',
                        'Repository %s: %s request, status %d.',
                    ),
                    self.name,
                    method,
                    response.status,
                )
                if response.status == 404:
                    return None
                if response.status != 200:
                    raise PluginsRepositoryError(
                        self.name,
                        f'The server returned status {response.status} for {url}.',
                    )
                return await response.text(encoding='utf-8')
        except PluginsRepositoryError:
            raise
        except TimeoutError as e:
            raise PluginsRepositoryError(self.name, 'The request timed out.') from e
        except Exception as e:
            raise PluginsRepositoryError(self.name, str(e)) from e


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
