from __future__ import annotations

from aiogram.types import Message, CallbackQuery, ReactionTypeEmoji
from aiogram.fsm.context import FSMContext

from conclave.platform.telegram import Router
from conclave.platform.telegram.ui import UIManager, MenuContext
lazy from conclave.app.components import FunPayComponent

from .ui import RefundMenuContext
from .states import EnteringReviewReplyState, EnteringReviewChatReplyState
from .menu_ids import ReviewMenuIDs
from .callbacks import (
    RefundCallback,
    AskRefundCallback,
    ReplyInChatCallback,
    ReplyInReviewCallback,
)


router = Router(name='app:funpay_component:telegram_extension:review_ui')


@router.callback_query(AskRefundCallback.filter())
async def ask_refund(
    query: CallbackQuery,
    telegram_ui_manager: UIManager,
    cbd: AskRefundCallback,
) -> None:
    await telegram_ui_manager.open_menu(
        menu_id=ReviewMenuIDs.refund_menu,
        context=RefundMenuContext(order_id=cbd.order_id),
        environment=query,
    )
    await query.answer()


@router.callback_query(RefundCallback.filter())
async def refund(
    query: CallbackQuery,
    telegram_ui_manager: UIManager,
    cbd: RefundCallback,
    funpay_component: FunPayComponent,
) -> None:
    try:
        await funpay_component.bot.refund(cbd.order_id)
    except Exception:
        # todo: log
        await query.answer(
            f'Произошла ошибка при возврате средств по заказу #{cbd.order_id}. Подробнее в логах.',
        )
    await telegram_ui_manager.close_session(cbd.session_id, trigger=query)


@router.callback_query(ReplyInReviewCallback.filter())
@router.callback_query(ReplyInChatCallback.filter())
async def set_reply_in_review_state(
    query: CallbackQuery,
    telegram_ui_manager: UIManager,
    cbd: ReplyInReviewCallback | ReplyInReviewCallback,
    state: FSMContext,
) -> None:
    in_chat = isinstance(cbd, ReplyInChatCallback)
    result = await telegram_ui_manager.open_menu(
        menu_id=ReviewMenuIDs.enter_review_chat_reply
        if in_chat
        else ReviewMenuIDs.enter_review_reply,
        context=MenuContext(),
        environment=query,
    )

    if isinstance(cbd, ReplyInChatCallback):
        state_data = EnteringReviewChatReplyState(
            chat_name=cbd.chat_name,
            session_id=result.session.id,
        )
    else:
        state_data = EnteringReviewReplyState(order_id=cbd.order_id, session_id=result.session.id)
    await state_data.set(state)
    await query.answer()


@router.message(EnteringReviewReplyState.filter())
async def reply_in_review(
    m: Message,
    state: FSMContext,
    telegram_ui_manager: UIManager,
    funpay_component: FunPayComponent,
) -> None:
    if not m.text:
        return

    state_data = await EnteringReviewReplyState.clear(state)
    if state_data.session_id:
        await telegram_ui_manager.close_session(state_data.session_id, trigger=m)

    try:
        await funpay_component.bot.review(
            order_id=state_data.order_id,
            text=m.text,
            rating=0,
        )
    except Exception:
        # todo: error log
        await m.answer('❌ Произошла ошибка при ответе на отзыв. Подробнее в логах.')
        return

    await m.react(reaction=[ReactionTypeEmoji(emoji='👍')])


@router.message(EnteringReviewChatReplyState.filter())
async def reply_in_review(
    m: Message,
    state: FSMContext,
    telegram_ui_manager: UIManager,
    funpay_component: FunPayComponent,
) -> None:
    if not m.text:
        return

    state_data = await EnteringReviewChatReplyState.clear(state)
    if state_data.session_id:
        await telegram_ui_manager.close_session(state_data.session_id, trigger=m)

    try:
        await funpay_component.bot.send_message(state_data.chat_name, m.text)
    except Exception:
        # todo: error log
        await m.answer('❌ Произошла ошибка при отправке сообщения. Подробнее в логах.')
        return

    await m.react(reaction=[ReactionTypeEmoji(emoji='👍')])
