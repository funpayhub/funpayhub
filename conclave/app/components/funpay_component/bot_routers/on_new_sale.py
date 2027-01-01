from __future__ import annotations


__all__ = ['router']

from typing import TYPE_CHECKING

from funpaybotengine import Router
from funpaybotengine.dispatching.events import NewSale

from conclave.loggers import funpay_component as logger

from conclave.platform.i18n import i
from conclave.platform.goods_source import GoodsSourcesManager
from conclave.platform.expressions.manager import ExpressionsManager

from conclave.app.futures import resolve_futures

from ._utils import send_response
from ..futures import HandlersFuturesKeys as Keys


if TYPE_CHECKING:
    from funpaybotengine.types import Message

    from conclave.app.components.funpay_component import FunPayComponent, FunPayProperties


router = Router(name='app-funpay_component-on_new_sale')


@router.on_new_sale(
    name='app-funpay_component-auto_delivery',
    outer_middlewares=[
        resolve_futures(
            Keys.auto_delivery.goods,
            Keys.auto_delivery.generated_response,
            Keys.auto_delivery.sent_messages,
        ),
    ],
)
async def deliver_goods(
    event: NewSale,
    funpay_properties: FunPayProperties,
    funpay_component: FunPayComponent,
    goods_manager: GoodsSourcesManager,
    expressions_manager: ExpressionsManager,
) -> None:

    order = await event.get_order_info()
    node = funpay_properties.auto_delivery.get_by_name(order.description, fullmatch=False)
    if node is None:
        logger.info(
            i(
                'app-funpay_component-auto_delivery-logs-no_rule',
                'No auto delivery rule for order %s (%s). Goods will not be delivered.',
            ),
            order.order_uid,
            order.description,
        )
        return

    if not node.auto_delivery.value or not node.delivery_text.value:
        logger.info(
            i(
                'app-funpay_component-auto_delivery-logs-disabled',
                'Auto delivery rule %s for order %s is disabled. Goods will not be delivered.',
            ),
            node.clean_id,
            order.order_uid,
        )
        return

    source_id = node.goods_source.value
    goods: list[str] = []
    if source_id:
        amount = 1
        if node.multi_delivery.value and order.type_data.amount:
            amount = max(int(order.type_data.amount), 1)
        try:
            goods = await goods_manager.pop_goods(source_id, amount)
        except Exception:
            logger.error(
                i(
                    'app-funpay_component-auto_delivery-logs-unable_to_get_goods',
                    'Unable to get %d goods from source %s for order %s.',
                ),
                amount,
                source_id,
                order.order_uid,
                exc_info=True,
            )
            raise
    Keys.auto_delivery.goods.set_result(event, goods)

    messages: list[Message] = []
    try:
        response = await expressions_manager.evaluate(string=node.delivery_text.value, event=event)
        Keys.auto_delivery.generated_response.set_result(event, response)
        async for msg in send_response(order.chat.node_name, response, funpay_component):
            messages.append(msg)
    except Exception:
        logger.error(
            i(
                'app-funpay_component-auto_delivery-logs-unable_to_deliver',
                'Unable to deliver goods for order %s.',
            ),
            order.order_uid,
            exc_info=True,
        )
        # Nothing reached the buyer: the goods go back to the source.
        if goods and not messages:
            try:
                await goods_manager.add_goods(source_id, goods)
            except Exception:
                logger.error(
                    i(
                        'app-funpay_component-auto_delivery-logs-unable_to_return_goods',
                        'Unable to return goods of order %s to source %s: %s',
                    ),
                    order.order_uid,
                    source_id,
                    goods,
                    exc_info=True,
                )
        raise
    Keys.auto_delivery.sent_messages.set_result(event, messages)

    logger.info(
        i(
            'app-funpay_component-auto_delivery-logs-done',
            'Goods for order %s have been delivered (%d pcs. from source %s).',
        ),
        order.order_uid,
        len(goods),
        source_id or '-',
    )
