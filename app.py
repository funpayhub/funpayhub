# ruff: noqa: E402
from __future__ import annotations


try:
    import monkeypatch
except ImportError:
    pass


import os
import sys
import html
import logging
import tomllib
from typing import Any
from pathlib import Path

from pyconfigtree import MutableParameter
from pyconfigtree.parameter.base import ParameterHookTypes

from conclave.loggers import app as logger
from conclave.platform.app import HubPlatformApp
from conclave.platform.i18n import global_translator
from conclave.app.properties import FunPayHubProperties
from conclave.app.expressions import get_app_expressions_manager
from conclave.platform.runtime import ExitCodes, LauncherEnvironment
from conclave.platform.updates import (
    Releases,
    UpdateResult,
    ReleaseInstaller,
    GitHubVersionsManager,
)
from conclave.platform.goods_source import (
    FileGoodsSource,
    GoodsSourcesManager,
    global_sources_manager,
)
from conclave.platform.logging.setup import setup_logging
from conclave.platform.app.dispatching import ParameterValueChangedEvent
from conclave.platform.plugin.exceptions import PluginError
from conclave.app.components.funpay_component import FunPayComponent, FunPayProperties
from conclave.app.components.telegram_component import TelegramComponent, TelegramProperties
from conclave.app.components.telegram_component.ui.main_menu.ui import is_safe_mode


setup_logging(global_translator())

REPO_URL = 'https://github.com/funpayhub/funpayhub'


def read_version() -> str:
    with (Path(__file__).parent / 'pyproject.toml').open('rb') as f:
        return str(tomllib.load(f)['project']['version'])


def notify_update_result(installer: ReleaseInstaller, telegram: TelegramComponent) -> None:
    try:
        result = installer.releases.pop_update_result()
    except Exception:
        logger.error('Unable to read update result.', exc_info=True)
        return
    if result is None:
        return

    logger.info('Update result: %s.', result)
    telegram.send_notification(['system', 'system'], _update_result_text(result))


def _update_result_text(result: UpdateResult) -> str:
    version = html.escape(str(result.version))
    previous = html.escape(str(result.previous)) if result.previous is not None else '—'
    message = f'\n\n<i>{html.escape(result.message)}</i>' if result.message else ''
    match result.status:
        case 'updated':
            return f'✅ <b>FunPay Hub обновлён:</b> {previous} → {version}'
        case 'rolled_back':
            return (
                f'⚠️ <b>Версия {version} не запустилась.</b> Возвращена версия {previous}.{message}'
            )
        case _:  # 'failed'
            return f'❌ <b>Не удалось перейти на версию {version}.</b>{message}'


async def load_file_goods_sources(goods_manager: GoodsSourcesManager) -> None:
    goods_path = Path('storage/goods_sources')
    if not goods_path.is_dir():
        return

    for i in goods_path.iterdir():
        if not i.is_file():
            continue
        if not i.suffix == '.txt':
            continue

        try:
            logger.info('Загружаю товарный файл %s', i)
            await goods_manager.add_source(FileGoodsSource, i)
        except Exception:
            logger.error('Произошла ошибка при загрузке товарного файла %s.', i, exc_info=True)
            continue


async def main() -> int:
    logger.info('Загружаю переводчик...')
    translator = global_translator()
    translator.add_translations('conclave/locales')

    logger.info('Загружаю настройки приложения...')
    props = FunPayHubProperties()
    await props.load()

    logger.info('Загружаю настройки Telegram компонента...')
    telegram_props = TelegramProperties()
    await telegram_props.load()
    telegram_component = TelegramComponent(properties=telegram_props)

    logger.info('Загружаю настройки FunPay компонента...')
    funpay_props = FunPayProperties()
    await funpay_props.load()
    funpay_component = FunPayComponent(properties=funpay_props)

    logger.info('Загружаю товарные файлы...')
    goods_manager = global_sources_manager()
    await load_file_goods_sources(goods_manager)

    logger.info('Делаю всякое...')

    async def tmp(param: MutableParameter[Any]) -> None:
        event = ParameterValueChangedEvent(parameter=param)
        await app.dispatcher.propagate_event(event=event)

    app = HubPlatformApp(
        version=read_version(),
        properties=props,
        goods_manager=goods_manager,
        translator=translator,
        components=[telegram_component, funpay_component],
        load_plugins=not is_safe_mode(),
    )
    app.expressions_manager.merge_from(get_app_expressions_manager())

    app.properties._hooks[ParameterHookTypes.PARAMETER_VALUE_CHANGED] = tmp

    async with GitHubVersionsManager(REPO_URL) as versions_manager:
        # None if the app was started without the launcher: updates are unavailable.
        env = LauncherEnvironment()
        installer = ReleaseInstaller(
            versions_manager=versions_manager,
            releases=Releases(path=env.releases_dir),
            launcher_protocol=env.protocol,
        )
        app.app_context.provide('App', 'versions_manager', versions_manager)
        app.app_context.provide('App', 'release_installer', installer)
        try:
            await app.setup()
        except PluginError:
            logger.critical('Ошибка плагинов. Нужен безопасный режим.', exc_info=True)
            logging.shutdown()
            os._exit(ExitCodes.RESTART_SAFE)
        if installer is not None:
            notify_update_result(installer, telegram_component)

        logger.info('Запускаю приложение...')
        await app.run()

    return app.exit_code


if __name__ == '__main__':
    import asyncio

    sys.exit(asyncio.run(main()))
