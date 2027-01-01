from __future__ import annotations


__all__ = [
    'DeleteSourceCallback',
    'ExportGoodsCallback',
    'StartFileSourceCreationCallback',
    'StartGoodsInputCallback',
]

from typing import Literal

from conclave.platform.telegram.ui.session_callback_data import SessionCallbackData


class StartFileSourceCreationCallback(
    SessionCallbackData,
    identifier='app-telegram_component-ui-goods_sources-start_file_source_creation',
):
    pass


class StartGoodsInputCallback(
    SessionCallbackData,
    identifier='app-telegram_component-ui-goods_sources-start_goods_input',
):
    source_id: str
    action: Literal['add', 'remove', 'replace']


class ExportGoodsCallback(
    SessionCallbackData,
    identifier='app-telegram_component-ui-goods_sources-export_goods',
):
    source_id: str


class DeleteSourceCallback(
    SessionCallbackData,
    identifier='app-telegram_component-ui-goods_sources-delete_source',
):
    source_id: str
