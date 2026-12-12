"""Example categories and expressions.

- General expressions (text, math, random) are registered in the root situation, so they are
  available everywhere.
- User and message expressions require ``UserTrait`` / ``MessageTrait`` and are registered in
  "New message"; order expressions require ``OrderTrait`` and are registered in "New order".
- ``$greeting`` is registered twice: a general one, and one that requires ``UserTrait`` and
  greets the user by name. When both fit, the more specific one is called.

Call syntax: ``$name`` or ``$name(arg1, arg2)``.
"""

from __future__ import annotations


__all__ = ['define_example_categories', 'register_example_expressions']

import math
import random
from typing import Any
from datetime import datetime

from trait_examples import UserTrait, OrderTrait, MessageTrait
from situation_examples import Situations
from hubplatform.expressions.docs import ArgDocs, ExpressionDocs
from hubplatform.expressions.traits import TraitsContainer
from hubplatform.expressions.manager import ExpressionsManager
from hubplatform.expressions.definition import expression
from hubplatform.expressions.manager.category import ExpressionsCategoryInfo


CATEGORIES: dict[tuple[str, ...], ExpressionsCategoryInfo] = {
    ('text',): ExpressionsCategoryInfo('Текст', 'Изменение текста'),
    ('math',): ExpressionsCategoryInfo('Математика', 'Вычисления с числами'),
    ('math', 'rounding'): ExpressionsCategoryInfo('Округление', 'Округление чисел'),
    ('random',): ExpressionsCategoryInfo('Случайное', 'Случайные числа и выбор'),
    ('user',): ExpressionsCategoryInfo('Пользователь', 'Данные пользователя'),
    ('message',): ExpressionsCategoryInfo('Сообщение', 'Данные сообщения'),
    ('order',): ExpressionsCategoryInfo('Заказ', 'Данные заказа'),
}


def define_example_categories(manager: ExpressionsManager) -> None:
    for path, info in CATEGORIES.items():
        manager.categories_tree.define_subcategory(path, info)


def _arg(key: str, name: str, overview: str, possible_values: str = 'Любой текст') -> ArgDocs:
    return ArgDocs(name=name, key=key, overview=overview, possible_values=possible_values)


def _number(key: str, name: str) -> ArgDocs:
    return _arg(key, name, name, possible_values='Любое число')


def _docs(name: str, overview: str, *args: ArgDocs) -> ExpressionDocs:
    return ExpressionDocs(name=name, overview=overview, args_docs={i.key: i for i in args})


def _format_number(value: float) -> str:
    return str(int(value)) if float(value).is_integer() else str(value)


# General
@expression(docs=_docs('Текущее время', 'Текущие дата и время, например 31.12.2026 23:59'))
async def now(traits: TraitsContainer) -> str:
    return datetime.now().strftime('%d.%m.%Y %H:%M')


@expression(docs=_docs('Приветствие', 'Приветствие в зависимости от времени суток'))
async def greeting(traits: TraitsContainer) -> str:
    hour = datetime.now().hour
    if 5 <= hour < 12:
        return 'Доброе утро'
    if 12 <= hour < 18:
        return 'Добрый день'
    return 'Добрый вечер'


@expression(
    UserTrait,
    docs=_docs(
        'Приветствие по имени', 'Приветствие с именем пользователя, например «Привет, Ivan»'
    ),
)
async def user_greeting(traits: TraitsContainer) -> str:
    return f'Привет, {traits[UserTrait].username}'


# Text
_TEXT = _arg('text', 'Текст', 'Текст, который нужно изменить')


@expression(docs=_docs('Заглавные буквы', 'Делает все буквы текста заглавными', _TEXT))
async def upper(traits: TraitsContainer, text: str) -> str:
    return str(text).upper()


@expression(docs=_docs('Строчные буквы', 'Делает все буквы текста строчными', _TEXT))
async def lower(traits: TraitsContainer, text: str) -> str:
    return str(text).lower()


@expression(
    docs=_docs(
        'Повтор',
        'Повторяет текст несколько раз',
        _TEXT,
        _number('times', 'Сколько раз повторить'),
    )
)
async def repeat(traits: TraitsContainer, text: str, times: Any) -> str:
    return str(text) * int(times)


# Math
_A, _B = _number('a', 'Первое число'), _number('b', 'Второе число')


def _binary(name: str, overview: str, op: Any) -> Any:
    @expression(docs=_docs(name, overview, _A, _B))
    async def call(traits: TraitsContainer, a: Any, b: Any) -> str:
        return _format_number(op(float(a), float(b)))

    return call


MATH = {
    'sum': _binary('Сумма', 'Складывает два числа', lambda a, b: a + b),
    'sub': _binary('Разность', 'Вычитает второе число из первого', lambda a, b: a - b),
    'mul': _binary('Произведение', 'Умножает два числа', lambda a, b: a * b),
    'div': _binary('Частное', 'Делит первое число на второе', lambda a, b: a / b),
    'pow': _binary('Степень', 'Возводит первое число в степень второго', lambda a, b: a**b),
    'min': _binary('Минимум', 'Меньшее из двух чисел', min),
    'max': _binary('Максимум', 'Большее из двух чисел', max),
    'mod': _binary('Остаток', 'Остаток от деления первого числа на второе', lambda a, b: a % b),
}


@expression(docs=_docs('Модуль', 'Модуль числа', _number('x', 'Число')))
async def abs_(traits: TraitsContainer, x: Any) -> str:
    return _format_number(abs(float(x)))


@expression(
    docs=_docs(
        'Округление',
        'Округляет число до нужного количества знаков после запятой',
        _number('x', 'Число'),
        _number('digits', 'Знаков после запятой'),
    )
)
async def round_(traits: TraitsContainer, x: Any, digits: Any = 0) -> str:
    return _format_number(round(float(x), int(digits)))


@expression(docs=_docs('Вниз', 'Округляет число вниз до целого', _number('x', 'Число')))
async def floor(traits: TraitsContainer, x: Any) -> str:
    return str(math.floor(float(x)))


@expression(docs=_docs('Вверх', 'Округляет число вверх до целого', _number('x', 'Число')))
async def ceil(traits: TraitsContainer, x: Any) -> str:
    return str(math.ceil(float(x)))


# Random
@expression(
    docs=_docs(
        'Случайное число',
        'Случайное целое число от a до b включительно',
        _number('a', 'От'),
        _number('b', 'До'),
    )
)
async def randint(traits: TraitsContainer, a: Any, b: Any) -> str:
    return str(random.randint(int(a), int(b)))


@expression(docs=_docs('Случайный выбор', 'Один из переданных вариантов', _TEXT))
async def choice(traits: TraitsContainer, *variants: str) -> str:
    return random.choice(variants) if variants else ''


# User
@expression(UserTrait, docs=_docs('Имя пользователя', 'Имя пользователя, который написал'))
async def username(traits: TraitsContainer) -> str:
    return traits[UserTrait].username


@expression(UserTrait, docs=_docs('ID пользователя', 'ID пользователя, который написал'))
async def user_id(traits: TraitsContainer) -> str:
    return traits[UserTrait].user_id


# Message
@expression(MessageTrait, docs=_docs('Текст сообщения', 'Текст сообщения пользователя'))
async def message_text(traits: TraitsContainer) -> str:
    return traits[MessageTrait].text


# Order
@expression(OrderTrait, docs=_docs('ID заказа', 'ID заказа, например ABCD1234'))
async def order_id(traits: TraitsContainer) -> str:
    return traits[OrderTrait].order_id


@expression(OrderTrait, docs=_docs('Название заказа', 'Краткое описание заказанного товара'))
async def order_title(traits: TraitsContainer) -> str:
    return traits[OrderTrait].title


@expression(OrderTrait, docs=_docs('Цена заказа', 'Сумма, которую заплатил покупатель'))
class OrderPrice:
    """A class expression with a renderer: the value is a number, the text is formatted."""

    def __init__(self) -> None:
        pass

    async def __call__(self, traits: TraitsContainer) -> float:
        return traits[OrderTrait].price

    async def render(self, traits: TraitsContainer, value: float) -> str:
        return f'{value:.2f} ₽'


def register_example_expressions(manager: ExpressionsManager) -> None:
    add = manager.add_expression

    add(now, 'now')
    add(greeting, 'greeting')
    add(user_greeting, 'greeting', situation=Situations.NEW_MESSAGE)

    add(upper, 'upper', category=('text',))
    add(lower, 'lower', category=('text',))
    add(repeat, 'repeat', category=('text',))

    for call_key, call in MATH.items():
        add(call, call_key, category=('math',))
    add(abs_, 'abs', category=('math',))
    add(round_, 'round', category=('math', 'rounding'))
    add(floor, 'floor', category=('math', 'rounding'))
    add(ceil, 'ceil', category=('math', 'rounding'))

    add(randint, 'randint', category=('random',))
    add(choice, 'choice', category=('random',))

    add(username, 'username', category=('user',), situation=Situations.NEW_MESSAGE)
    add(user_id, 'user_id', category=('user',), situation=Situations.NEW_MESSAGE)
    add(message_text, 'message', category=('message',), situation=Situations.NEW_MESSAGE)

    add(order_id, 'order_id', category=('order',), situation=Situations.NEW_ORDER)
    add(order_title, 'order_title', category=('order',), situation=Situations.NEW_ORDER)
    add(OrderPrice, 'order_price', category=('order',), situation=Situations.NEW_ORDER)
