from __future__ import annotations


__all__ = [
    'AUTO_DELIVERY_GENERATED',
    'AUTO_DELIVERY_GOODS',
    'AUTO_DELIVERY_SENT',
    'router',
]

from typing import TYPE_CHECKING
from asyncio import Future

from funpaybotengine import Router
from hubplatform.i18n import i
from hubplatform.goods_source import GoodsSourcesManager
from hubplatform.expressions.manager import EvaluationResult, ExpressionsManager
from funpaybotengine.dispatching.events import NewSale

from dothub.loggers import funpay_component as logger

from ._utils import send_response
from ..futures import create_futures, resolve_futures


if TYPE_CHECKING:
    from funpaybotengine.types import Message

    from dothub.app.components.funpay_component import FunPayComponent, FunPayProperties


router = Router(name='app:on_new_sale')


AUTO_DELIVERY_GOODS = '__hubplatform_autodelivery_goods__'
"""Event key with the goods taken from the goods source for this sale (``list[str]``)."""

AUTO_DELIVERY_GENERATED = 'app:funpay_component:auto_delivery:generated_response'
AUTO_DELIVERY_SENT = 'app:funpay_component:auto_delivery:sent_response'


router.on_new_sale.manager_inner_middleware.register_middleware(
    create_futures(AUTO_DELIVERY_GENERATED, AUTO_DELIVERY_SENT),
)


@router.on_new_sale(
    name='app:funpay_component:auto_delivery',
    outer_middlewares=[resolve_futures(AUTO_DELIVERY_GENERATED, AUTO_DELIVERY_SENT)],
)
async def deliver_goods(
    event: NewSale,
    funpay_properties: FunPayProperties,
    funpay_component: FunPayComponent,
    goods_manager: GoodsSourcesManager,
    expressions_manager: ExpressionsManager,
) -> None:
    generated: Future[EvaluationResult | None] = event[AUTO_DELIVERY_GENERATED]
    sent: Future[list[Message] | None] = event[AUTO_DELIVERY_SENT]

    order = await event.get_order_info()
    node = funpay_properties.auto_delivery.get_by_name(order.description, fullmatch=False)
    if node is None:
        logger.info(
            i(
                'fp_component-auto_delivery-no_rule',
                'No auto delivery rule for order %s (%s). Goods will not be delivered.',
            ),
            order.order_uid,
            order.description,
        )
        return

    if not node.auto_delivery.value or not node.delivery_text.value:
        logger.info(
            i(
                'fp_component-auto_delivery-disabled',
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
                    'fp_component-auto_delivery-unable_to_get_goods',
                    'Unable to get %d goods from source %s for order %s.',
                ),
                amount,
                source_id,
                order.order_uid,
                exc_info=True,
            )
            raise
    event[AUTO_DELIVERY_GOODS] = goods

    messages: list[Message] = []
    try:
        response = await expressions_manager.evaluate(string=node.delivery_text.value, event=event)
        generated.set_result(response)
        async for msg in send_response(event.message, response, funpay_component):
            messages.append(msg)
    except Exception:
        logger.error(
            i(
                'fp_component-auto_delivery-unable_to_deliver',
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
                        'fp_component-auto_delivery-unable_to_return_goods',
                        'Unable to return goods of order %s to source %s: %s',
                    ),
                    order.order_uid,
                    source_id,
                    goods,
                    exc_info=True,
                )
        raise
    sent.set_result(messages)

    logger.info(
        i(
            'fp_component-auto_delivery-done',
            'Goods for order %s have been delivered (%d pcs. from source %s).',
        ),
        order.order_uid,
        len(goods),
        source_id or '-',
    )
