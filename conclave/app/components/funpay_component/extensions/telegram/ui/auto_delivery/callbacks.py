from __future__ import annotations

from conclave.platform.telegram.ui import SessionCallbackData


class DeleteAutoDeliveryRuleCallback(SessionCallbackData, identifier='delete_ad_rule'):
    rule: str


class OpenBindGoodsMenuCallback(SessionCallbackData, identifier='open_bind_goods_menu'):
    rule: str


class BindGoodsSourceToAutoDeliveryCallback(
    SessionCallbackData,
    identifier='bind_goods_source_to_ad',
):
    rule: str
    source_id: str
