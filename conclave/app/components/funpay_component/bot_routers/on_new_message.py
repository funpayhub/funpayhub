from __future__ import annotations

from typing import TYPE_CHECKING, Any

from funpaybotengine import Router
from funpaybotengine.types import Message, CurrentlyViewingOfferInfo
from funpaybotengine.runner import EventsPack
from funpaybotengine.types.enums import MessageType
from funpaybotengine.dispatching.events import NewMessage

from conclave.loggers import funpay_component as logger
from conclave.app.futures import resolve_futures
from conclave.platform.expressions.manager import ExpressionsManager

from ._utils import send_response
from ..futures import HandlersFuturesKeys as Keys
from ..properties.auto_response import CommandNode


if TYPE_CHECKING:
    from conclave.app.components.funpay_component import FunPayComponent, FunPayProperties

    from ..greetings_cache import GreetingsCache
    from ..properties.first_response import FirstResponseToOfferNode


router = Router(name='app:on_new_message')


async def command_filter(
    event: NewMessage,
    funpay_props: FunPayProperties,
) -> dict[str, Any] | bool:
    if event.message.sender_id in [0, 500]:
        return False

    if not event.message.text:
        return False

    node = funpay_props.auto_response.get_command_node(event.message.text)
    if node is None:
        return False

    if event.message.from_me and not node.react_on_me.value:
        return False
    if not event.message.from_me and not node.react_on_others.value:
        return False
    if not node.reply.value:
        return False
    return {'command_node': node}


@router.on_new_message(
    command_filter,
    name='app:funpay_component:run_command',
    outer_middlewares=[
        resolve_futures(Keys.auto_response.generated_response, Keys.auto_response.sent_messages),
    ],
)
async def run_command(
    event: NewMessage,
    command_node: CommandNode,
    funpay_component: FunPayComponent,
    expressions_manager: ExpressionsManager,
) -> None:

    response = await expressions_manager.evaluate(
        string=command_node.response_text.value,
        event=event,
        ignore_errors=command_node.ignore_expression_errors.value,
    )
    Keys.auto_response.generated_response.set_result(event, response)

    Keys.auto_response.sent_messages.set_result(
        event,
        [i async for i in send_response(event.message, response, funpay_component)],
    )


SYSTEM_SENDER_IDS = (0, 500)


@router.on_new_message(
    name='app:funpay_component:first_response',
    outer_middlewares=[
        resolve_futures(Keys.first_response.generated_response, Keys.first_response.sent_messages),
    ],
)
async def send_first_response(
    event: NewMessage,
    events_pack: EventsPack,
    funpay_props: FunPayProperties,
    funpay_component: FunPayComponent,
    first_response_cache: GreetingsCache,
    expressions_manager: ExpressionsManager,
) -> None:

    message = event.message
    chat_id = message.chat_id
    sender_id = message.sender_id
    props = funpay_props.first_response

    if not isinstance(chat_id, int):
        return
    if not props.text.value and not props.offer_overrides.has_offers:
        return

    # A chat with a new order gets no greeting: it is just marked as not new.
    has_new_order = any(
        isinstance(i, NewMessage)
        and i.message.chat_id == chat_id
        and i.message.meta.type is MessageType.NEW_ORDER
        for i in events_pack.events
    )
    from_interlocutor = (
        not message.from_me and sender_id is not None and sender_id not in SYSTEM_SENDER_IDS
    )
    if not has_new_order and not from_interlocutor:
        return

    if not await first_response_cache.is_new(chat_id, max_age=props.timeout.value):
        return

    if has_new_order:
        await first_response_cache.update(chat_id)
        return

    text = props.text.value
    if props.offer_overrides.has_offers and sender_id is not None:
        offer = await _get_viewing_offer(funpay_component, sender_id)
        offer_props: FirstResponseToOfferNode | None = None
        if offer is not None and offer.id is not None:
            offer_props = props.offer_overrides.get_by_id(offer.id)
        if offer_props is None and offer is not None and offer.title:
            offer_props = props.offer_overrides.get_by_name(offer.title)
        if offer_props is not None:
            text = offer_props.text.value

    if not text:
        return

    response = await expressions_manager.evaluate(string=text, event=event, ignore_errors=True)
    Keys.first_response.generated_response.set_result(event, response)

    messages: list[Message] = []
    try:
        async for i in send_response(message, response, funpay_component):
            messages.append(i)
    finally:
        # Even if only a part of the greeting was sent, do not greet this chat again.
        if messages:
            await first_response_cache.update(chat_id)
    Keys.first_response.sent_messages.set_result(event, messages)


async def _get_viewing_offer(
    funpay_component: FunPayComponent,
    user_id: int,
) -> CurrentlyViewingOfferInfo | None:
    """Returns the offer the user is currently viewing, or ``None``."""
    try:
        offer = await funpay_component.bot.get_currently_viewing_offer(user_id=user_id)
    except Exception:
        logger.error('Failed to get currently viewing offer of user %s.', user_id, exc_info=True)
        return None
    return offer if isinstance(offer, CurrentlyViewingOfferInfo) else None
