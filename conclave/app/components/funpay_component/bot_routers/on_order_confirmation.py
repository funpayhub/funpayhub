from __future__ import annotations

from funpaybotengine import Router
from conclave.platform.i18n import i
from conclave.platform.expressions.manager import ExpressionsManager
from funpaybotengine.dispatching.events import SaleStatusChanged

from conclave.loggers import funpay_component as logger
from conclave.app.components.funpay_component.expressions.fragments import FunPayImageFragment
lazy from conclave.app.components import FunPayComponent
lazy from conclave.app.components.funpay_component import FunPayProperties


router = Router(name='app:on_order')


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
            'fp_component-on_sale_confirmation-detected',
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
                i('fp_component-on_sale_confirmation-override_disabled'),
                i("Found an override %s, but it is disabled. Thank message won't be sent."),
                override.clean_id,
            )
            return
        text = override.response_text.value
        logger.info(
            i('fp_component-on_sale_confirmation-override_found', 'Found an override %s.'),
            override.clean_id,
        )

    elif props.reply_in_chat.value and props.response_text.value:
        logger.info(
            i(
                'fp_component-on_sale_confirmation-using_default',
                "Didn't found an override for %s. Using default values.",
            ),
            order.description,
        )
        text = props.response_text.value
    else:
        logger.info(
            i(
                'fp_component-on_sale_confirmation-disabled',
                "Didn't find an override for order %s. Default settings are disabled. "
                "Thank message won't be sent.",
            ),
            order.description,
        )
        return

    result = await expressions_manager.evaluate(string=text, event=event)
    for j in result.parts:
        if isinstance(j, str):
            result = await funpay_component.bot.send_message(event.message.chat_id or 0, text=j)
            await funpay_component.mark_message_as_automatic(result.id)
        if isinstance(j, FunPayImageFragment):
            await funpay_component.bot.send_message(
                chat_id=event.message.chat_id or 0,
                image=j.image_id,
            )
    logger.info(i('fp_component-on_sale_confirmation-done', 'Thank message has been sent.'))
