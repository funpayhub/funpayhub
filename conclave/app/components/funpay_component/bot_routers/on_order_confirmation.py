from __future__ import annotations

from funpaybotengine import Router
from funpaybotengine.dispatching.events import SaleStatusChanged

from conclave.loggers import funpay_component as logger

from conclave.platform.i18n import i
from conclave.platform.expressions.manager import ExpressionsManager

lazy from conclave.app.components import FunPayComponent
lazy from conclave.app.components.funpay_component import FunPayProperties

from ._utils import send_response


router = Router(name='app-funpay_component-on_order')


@router.on_sale_closed()
async def send_thank_you(
    event: SaleStatusChanged,
    expressions_manager: ExpressionsManager,
    funpay_properties: FunPayProperties,
    funpay_component: FunPayComponent,
) -> None:
    order = await event.get_order_info()
    logger.info(
        i(
            'app-funpay_component-on_sale_confirmation-logs-detected',
            "Checking if it's possible to thank a user %s for confirmation of order %s (%s).",
        ),
        order.buyer.name,
        order.order_uid,
        order.description,
    )
    props = funpay_properties.on_sale_confirmation
    override = props.offer_overrides.get_by_name(order.description)
    if override is not None:
        if not override.reply_in_chat.value or not override.response_text.value:
            logger.info(
                i('app-funpay_component-on_sale_confirmation-logs-override_disabled'),
                i("Found an override %s, but it is disabled. Thank message won't be sent."),
                override.clean_id,
            )
            return
        text = override.response_text.value
        logger.info(
            i(
                'app-funpay_component-on_sale_confirmation-logs-override_found',
                'Found an override %s.',
            ),
            override.clean_id,
        )

    elif props.reply_in_chat.value and props.response_text.value:
        logger.info(
            i(
                'app-funpay_component-on_sale_confirmation-logs-using_default',
                "Didn't found an override for %s. Using default values.",
            ),
            order.description,
        )
        text = props.response_text.value
    else:
        logger.info(
            i(
                'app-funpay_component-on_sale_confirmation-logs-disabled',
                "Didn't find an override for order %s. Default settings are disabled. "
                "Thank message won't be sent.",
            ),
            order.description,
        )
        return

    response = await expressions_manager.evaluate(string=text, event=event)
    async for _ in send_response(order.chat.node_name, response, funpay_component):
        pass
    logger.info(
        i('app-funpay_component-on_sale_confirmation-logs-done', 'Thank message has been sent.'),
    )
