from __future__ import annotations


__all__ = ['TelegramPluginSource']

from pathlib import Path
from tempfile import TemporaryFile

from aiogram import Bot
from aiogram.types import Document

from conclave.platform.plugin.source import (
    PluginSource,
    ZipPluginSource,
    TarGzPluginSource,
    ArchivePluginSource,
)
from conclave.platform.plugin.exceptions import PluginFetchError


class TelegramPluginSource(PluginSource):
    """Downloads a ``.zip`` or ``.tar.gz`` file from Telegram and unpacks a plugin from it.

    :param bot: Bot that received the file.
    :param document: File with the plugin.
    """

    def __init__(self, bot: Bot, document: Document) -> None:
        self._bot = bot
        self._document = document

    async def _fetch(self, destination: Path) -> None:
        name = (self._document.file_name or '').lower()
        source: type[ArchivePluginSource]
        if name.endswith('.zip'):
            source = ZipPluginSource
        elif name.endswith('.tar.gz'):
            source = TarGzPluginSource
        else:
            raise PluginFetchError('The file must be one of these types: .zip, .tar.gz.')

        # The system deletes this file when it is closed.
        with TemporaryFile() as archive:
            await self._bot.download(self._document, destination=archive)
            archive.seek(0)
            await source(archive).fetch(destination)
