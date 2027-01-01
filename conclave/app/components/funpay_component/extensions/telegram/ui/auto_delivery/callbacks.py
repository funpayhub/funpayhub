from __future__ import annotations

from conclave.platform.telegram.ui import SessionCallbackData


class DeleteAutoDeliveryRuleCallback(
    SessionCallbackData,
    identifier='app-funpay_component-telegram_extension-auto_delivery-delete_ad_rule',
):
    rule: str


class OpenBindGoodsMenuCallback(
    SessionCallbackData,
    identifier='app-funpay_component-telegram_extension-auto_delivery-open_bind_goods_menu',
):
    rule: str


class BindGoodsSourceToAutoDeliveryCallback(
    SessionCallbackData,
    identifier='app-funpay_component-telegram_extension-auto_delivery-bind_goods_source_to_ad',
):
    rule: str
    source_id: str
