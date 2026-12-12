"""Example traits, the events they are taken from, and the providers that take them.

A trait is a piece of data an expression can require: an expression that requires
``UserTrait`` is only called when a provider returned a ``UserTrait`` for the event.
Traits are kept in a set, so they must be hashable (frozen dataclasses).
"""

from __future__ import annotations


__all__ = [
    'UserTrait',
    'MessageTrait',
    'OrderTrait',
    'ExampleMessageEvent',
    'ExampleOrderEvent',
    'register_example_trait_providers',
]

from dataclasses import dataclass

from eventry.asyncio import Event
from hubplatform.expressions.traits import Trait
from hubplatform.expressions.manager import ExpressionsManager


@dataclass(frozen=True)
class UserTrait(Trait):
    """The user who sent the message."""

    user_id: str
    username: str


@dataclass(frozen=True)
class MessageTrait(Trait):
    """The message the text is sent in reply to."""

    text: str


@dataclass(frozen=True)
class OrderTrait(Trait):
    """The order the text is sent for."""

    order_id: str
    title: str
    price: float


class ExampleMessageEvent(Event, event_name='examples.new_message'):
    def __init__(self, user_id: str, username: str, text: str) -> None:
        super().__init__()
        self.user_id = user_id
        self.username = username
        self.text = text


class ExampleOrderEvent(ExampleMessageEvent, event_name='examples.new_order'):
    """A new order. Orders come as messages, so the message providers run for them too."""

    def __init__(
        self,
        user_id: str,
        username: str,
        text: str,
        order_id: str,
        title: str,
        price: float,
    ) -> None:
        super().__init__(user_id=user_id, username=username, text=text)
        self.order_id = order_id
        self.title = title
        self.price = price


async def user_trait(event: ExampleMessageEvent) -> UserTrait:
    return UserTrait(user_id=event.user_id, username=event.username)


async def message_trait(event: ExampleMessageEvent) -> MessageTrait:
    return MessageTrait(text=event.text)


async def order_trait(event: ExampleOrderEvent) -> OrderTrait:
    return OrderTrait(order_id=event.order_id, title=event.title, price=event.price)


def register_example_trait_providers(manager: ExpressionsManager) -> None:
    providers = manager.traits_provider
    is_message = lambda event: isinstance(event, ExampleMessageEvent)  # noqa: E731
    is_order = lambda event: isinstance(event, ExampleOrderEvent)  # noqa: E731

    providers(is_message, name='examples:user')(user_trait)
    providers(is_message, name='examples:message')(message_trait)
    providers(is_order, name='examples:order')(order_trait)
