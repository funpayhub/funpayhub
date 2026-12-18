from __future__ import annotations

from typing import TYPE_CHECKING, Any
from asyncio import Future

from funpaybotengine import Router
from funpaybotengine.types import Message, CurrentlyViewingOfferInfo
from funpaybotengine.runner import EventsPack
from funpaybotengine.types.enums import MessageType
from hubplatform.expressions.manager import EvaluationResult, ExpressionsManager
from funpaybotengine.dispatching.events import NewMessage, ChatChanged

from dothub.loggers import funpay_component as logger
from dothub.app.components.telegram_component import TelegramProperties

from ._utils import send_response
from ..futures import create_futures, resolve_futures
from ..properties.auto_response import CommandNode
from ..extensions.telegram.new_message_ui.ui import NewFunPayMessageMenuContext
from ..extensions.telegram.new_message_ui.menu_ids import NewFunPayMessageUIMenuIDs


if TYPE_CHECKING:
    from dothub.app.components.funpay_component import FunPayComponent, FunPayProperties
    from dothub.app.components.telegram_component import TelegramComponent

    from ..first_response_cache import FirstResponseCache
    from ..properties.first_response import FirstResponseToOfferNode


router = Router(name='app:on_new_message')


NOTIFICATIONS = 'app:funpay_component:new_message_notification:sent_notifications'

AUTO_RESPONSE_GENERATED = 'app:funpay_component:auto_response:generated_response'
AUTO_RESPONSE_SENT = 'app:funpay_component:auto_response:sent_response'

FIRST_RESPONSE_GENERATED = 'app:funpay_component:first_response:generated_response'
FIRST_RESPONSE_SENT = 'app:funpay_component:first_response:sent_response'


router.on_chat_changed.manager_inner_middleware.register_middleware(create_futures(NOTIFICATIONS))
router.on_new_message.manager_inner_middleware.register_middleware(
    create_futures(
        AUTO_RESPONSE_GENERATED,
        AUTO_RESPONSE_SENT,
        FIRST_RESPONSE_GENERATED,
        FIRST_RESPONSE_SENT,
    ),
)


@router.on_chat_changed(
    name='app:new_message_notification',
    outer_middlewares=[resolve_futures(NOTIFICATIONS)],
)
async def send_new_message_notification(
    event: ChatChanged,
    events_pack: EventsPack,
    telegram_component: TelegramComponent,
    telegram_properties: TelegramProperties,
    funpay_component: FunPayComponent,
) -> None:
    msgs: list[Message] = []
    appearance_props = telegram_properties.appearance.new_message_appearance

    automatic_msgs: set[int] = set()
    manual_msgs: set[int] = set()

    for i in events_pack.events:
        if not isinstance(i, NewMessage) or i.message.chat_id != event.chat_preview.id:
            continue

        through_app = await funpay_component.is_sent_through_app(i.message.id)
        automatic = await funpay_component.is_automatic_message(i.message.id)
        manual = through_app and not automatic
        if automatic_msgs:
            automatic_msgs.add(i.message.id)
        if manual:
            manual_msgs.add(i.message.id)

        if manual and not appearance_props.show_mine_from_hub.value:
            continue
        if automatic and not appearance_props.show_automatic.value:
            continue
        if i.message.from_me and not appearance_props.show_mine.value:
            continue
        msgs.append(i.message)

    if not msgs:
        return

    only_mine = True
    only_automatic = True
    only_mine_from_hub = True

    for i in msgs:
        manual = i.id in manual_msgs
        automatic = i.id in automatic_msgs

        only_mine &= i.from_me and not manual and not automatic
        only_mine_from_hub &= manual
        only_automatic &= automatic

    if any(
        [
            only_mine and not appearance_props.show_if_mine_only.value,
            only_automatic and not appearance_props.show_automatic_only.value,
            only_mine_from_hub and not appearance_props.show_mine_from_hub_only.value,
        ],
    ):
        return

    tasks = telegram_component.send_menu_notification(
        menu_id=NewFunPayMessageUIMenuIDs.new_message,
        menu_context=NewFunPayMessageMenuContext(
            funpay_chat_name=event.chat_preview.username,
            funpay_chat_id=event.chat_preview.id,
            messages=msgs,
        ),
        notifications_channel_path=['funpay', 'new_message'],
    )
    event[NOTIFICATIONS].set_result(tasks)


async def command_filter(
    event: NewMessage,
    funpay_props: FunPayProperties,
) -> dict[str, Any] | bool:
    if event.message.sender_id in [0, 500]:
        return False

    if not event.message.text or event.message.text not in funpay_props.auto_response.subnodes:
        return False

    node = funpay_props.auto_response.get_command_node(event.message.text)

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
    outer_middlewares=[resolve_futures(AUTO_RESPONSE_GENERATED, AUTO_RESPONSE_SENT)],
)
async def run_command(
    event: NewMessage,
    command_node: CommandNode,
    funpay_component: FunPayComponent,
    expressions_manager: ExpressionsManager,
) -> None:
    generated: Future[EvaluationResult | None] = event[AUTO_RESPONSE_GENERATED]
    sent: Future[list[Message] | None] = event[AUTO_RESPONSE_SENT]

    response = await expressions_manager.evaluate(
        string=command_node.response_text.value,
        event=event,
        ignore_errors=command_node.ignore_expression_errors.value,
    )
    generated.set_result(response)

    sent.set_result([i async for i in send_response(event.message, response, funpay_component)])


SYSTEM_SENDER_IDS = (0, 500)


@router.on_new_message(
    name='app:funpay_component:first_response',
    outer_middlewares=[resolve_futures(FIRST_RESPONSE_GENERATED, FIRST_RESPONSE_SENT)],
)
async def send_first_response(
    event: NewMessage,
    events_pack: EventsPack,
    funpay_props: FunPayProperties,
    funpay_component: FunPayComponent,
    first_response_cache: FirstResponseCache,
    expressions_manager: ExpressionsManager,
) -> None:
    generated: Future[EvaluationResult | None] = event[FIRST_RESPONSE_GENERATED]
    sent: Future[list[Message] | None] = event[FIRST_RESPONSE_SENT]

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
    generated.set_result(response)

    messages: list[Message] = []
    try:
        async for i in send_response(message, response, funpay_component):
            messages.append(i)
    finally:
        # Even if only a part of the greeting was sent, do not greet this chat again.
        if messages:
            await first_response_cache.update(chat_id)
    sent.set_result(messages)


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
