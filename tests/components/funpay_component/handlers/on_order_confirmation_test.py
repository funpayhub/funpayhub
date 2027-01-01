from __future__ import annotations

from typing import Any, cast
from pathlib import Path
from unittest.mock import MagicMock, create_autospec

import pytest
from funpaybotengine import Bot
from funpaybotengine.types import Message
from funpaybotengine.dispatching import SaleClosed
from funpaybotengine.types.new_api import (
    FeedEvent,
    OrderInfo,
    OrderInfoChat,
    FeedEventOrder,
    OrderInfoCounterparty,
)

from conclave.platform.expressions.manager import ExpressionsManager

from conclave.app.components import FunPayComponent
from conclave.app.components.funpay_component import FunPayProperties
from conclave.app.components.funpay_component.bot_routers.on_order_confirmation import (
    send_thank_you,
)


CHAT_NAME = 'users-1-12345'


def _as_mock(val: Any) -> MagicMock:
    return cast(MagicMock, val)


@pytest.fixture()
def mock_response_message() -> Message:
    return Message.model_construct(id=100)


@pytest.fixture
def funpay_bot(mock_response_message: Message) -> Bot:
    spec: Bot = create_autospec(spec=Bot)
    _as_mock(spec.send_message).return_value = mock_response_message
    return spec


@pytest.fixture
def funpay_component(funpay_bot) -> FunPayComponent:
    spec: FunPayComponent = create_autospec(spec=FunPayComponent)
    spec.bot = funpay_bot
    return spec


@pytest.fixture
def funpay_properties(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> FunPayProperties:
    monkeypatch.chdir(tmp_path)
    return FunPayProperties()


@pytest.fixture
def expressions_manager() -> ExpressionsManager:
    return ExpressionsManager()


@pytest.fixture
def event() -> SaleClosed:
    feed_event = FeedEvent.model_construct(
        type='order.closed',
        order=FeedEventOrder(order_uid='ABCDEFGH', role='seller'),
    )
    event = SaleClosed(object=feed_event, tag='')
    event._order_info = OrderInfo.model_construct(
        order_uid='ABCDEFGH',
        description='Mock order',
        buyer=OrderInfoCounterparty(user_id=12345, name='MockUser'),
        chat=OrderInfoChat(node_name=CHAT_NAME),
    )
    return event


DEFAULT_TEXT = 'Default Text'
OVERRIDE_TEXT = 'Override Text'


@pytest.mark.asyncio
@pytest.mark.parametrize(
    (
        'override_exists',
        'override_enabled',
        'override_text',
        'default_enabled',
        'default_text',
        'expected_text',
    ),
    [
        pytest.param(False, False, '', True, DEFAULT_TEXT, DEFAULT_TEXT, id='default'),
        pytest.param(False, False, '', True, '', None, id='empty_default'),
        pytest.param(False, False, '', False, DEFAULT_TEXT, None, id='disabled_default'),
        pytest.param(
            True,
            True,
            OVERRIDE_TEXT,
            True,
            DEFAULT_TEXT,
            OVERRIDE_TEXT,
            id='override_enabled',
        ),
        pytest.param(True, False, OVERRIDE_TEXT, True, DEFAULT_TEXT, None, id='override_disabled'),
        pytest.param(True, True, '', True, DEFAULT_TEXT, None, id='override_empty'),
    ],
)
async def test_order_confirmation(
    event: SaleClosed,
    funpay_component: FunPayComponent,
    funpay_properties: FunPayProperties,
    expressions_manager: ExpressionsManager,
    mock_response_message: Message,
    default_text: str,
    default_enabled: bool,
    override_exists: bool,
    override_enabled: bool,
    override_text: str,
    expected_text: str | None,
) -> None:
    props = funpay_properties.on_sale_confirmation
    await props.response_text.set_value(default_text, save=False)
    await props.reply_in_chat.set_value(default_enabled, save=False)

    if override_exists:
        override = await props.offer_overrides.add_by_name(
            (await event.get_order_info()).description,
        )
        await override.reply_in_chat.set_value(override_enabled, save=False)
        await override.response_text.set_value(override_text, save=False)

    await send_thank_you(
        event=event,
        expressions_manager=expressions_manager,
        funpay_component=funpay_component,
        funpay_properties=funpay_properties,
    )

    if expected_text is None:
        assert _as_mock(funpay_component.bot.send_message).call_count == 0
        assert _as_mock(funpay_component.mark_message_as_automatic).call_count == 0
        return

    assert _as_mock(funpay_component.bot.send_message).call_count == 1
    assert _as_mock(funpay_component.bot.send_message).call_args.args == (CHAT_NAME,)
    assert _as_mock(funpay_component.bot.send_message).call_args.kwargs == {'text': expected_text}
    assert _as_mock(funpay_component.mark_message_as_automatic).call_count == 1
    assert _as_mock(funpay_component.mark_message_as_automatic).call_args.args == (
        mock_response_message.id,
    )
