from __future__ import annotations

import math
from typing import Any
from decimal import ROUND_HALF_UP, Context, Decimal, InvalidOperation

from conclave.platform.expressions.docs import ArgDocs, UsageExample, ExpressionDocs
from conclave.platform.expressions.traits import TraitsContainer
from conclave.platform.expressions.manager import ExpressionsManager
from conclave.platform.expressions.definition import expression


_mgr = ExpressionsManager()
CATEGORY_PATH = ('app-expressions-categories-math',)

# Division keeps 28 digits, results are rounded to 20. This way 100 / 3 * 3 is 100, not 99.99...
_RESULT_CONTEXT = Context(prec=20)


def _number(value: Any) -> Decimal:
    """Converts an argument to a number. Spaces are ignored: ``1 500`` is ``1500``."""
    try:
        number = Decimal(str(value).replace(' ', ''))
    except InvalidOperation as e:
        raise ValueError(f'Не удалось преобразовать {value!r} в число.') from e

    if not number.is_finite():
        raise ValueError(f'Не удалось преобразовать {value!r} в число.')
    return number


def _result(value: Decimal) -> Decimal:
    """Removes calculation noise and trailing zeros: ``5.00`` is ``5``."""
    # `+ 0` turns `1E+2`, which is how `normalize` writes 100, back into `100`.
    return _RESULT_CONTEXT.plus(value).normalize() + 0


@_mgr.register(call_key='sum', category=CATEGORY_PATH)
@expression(
    docs=ExpressionDocs(
        name='Сложение',
        overview='Складывает числа.',
        args_docs={
            'numbers': ArgDocs(
                name='Числа',
                key='numbers',
                overview='Числа, которые нужно сложить. Их может быть сколько угодно.',
                possible_values='Любые числа',
                kind='variadic',
            ),
        },
        usage_examples=[
            UsageExample(
                example='${expression_call_key}(100, 250, 50)',
                description='Результат: «400».',
            ),
            UsageExample(
                example=(
                    'Аккаунт — 500 ₽, гарантия — 99 ₽. Итого: ${expression_call_key}(500, 99) ₽'
                ),
                description='Результат: «Аккаунт — 500 ₽, гарантия — 99 ₽. Итого: 599 ₽».',
            ),
            UsageExample(
                example='${expression_call_key}(500, -50)',
                description='Результат: «450».\nОтрицательное число уменьшает сумму.',
            ),
            UsageExample(
                example='${expression_call_key}(19.99, 0.01)',
                description='Результат: «20».\nЛишние нули после точки не показываются.',
            ),
        ],
    ),
)
async def add(_: TraitsContainer, *numbers: Any) -> Decimal:
    return _result(sum((_number(i) for i in numbers), Decimal(0)))


@_mgr.register(call_key='sub', category=CATEGORY_PATH)
@expression(
    docs=ExpressionDocs(
        name='Вычитание',
        overview='Вычитает второе число из первого.',
        args_docs={
            'a': ArgDocs(
                name='Из чего вычесть',
                key='a',
                overview='Число, из которого вычитают.',
                possible_values='Любое число',
            ),
            'b': ArgDocs(
                name='Сколько вычесть',
                key='b',
                overview='Число, которое вычитают.',
                possible_values='Любое число',
            ),
        },
        usage_examples=[
            UsageExample(
                example='${expression_call_key}(1000, 350)',
                description='Результат: «650».',
            ),
            UsageExample(
                example='Осталось ${expression_call_key}(100, 35) ключей из 100',
                description='Результат: «Осталось 65 ключей из 100».',
            ),
            UsageExample(
                example='${expression_call_key}(100, 150)',
                description=(
                    'Результат: «-50».\n'
                    'Второе число больше первого, поэтому результат отрицательный.'
                ),
            ),
        ],
    ),
)
async def subtract(_: TraitsContainer, a: Any, b: Any) -> Decimal:
    return _result(_number(a) - _number(b))


@_mgr.register(call_key='mul', category=CATEGORY_PATH)
@expression(
    docs=ExpressionDocs(
        name='Умножение',
        overview='Умножает числа друг на друга.',
        args_docs={
            'numbers': ArgDocs(
                name='Числа',
                key='numbers',
                overview='Числа, которые нужно умножить. Их может быть сколько угодно.',
                possible_values='Любые числа',
                kind='variadic',
            ),
        },
        usage_examples=[
            UsageExample(
                example='${expression_call_key}(15, 20)',
                description='Результат: «300».',
            ),
            UsageExample(
                example='3 ключа по 149 ₽ — всего ${expression_call_key}(3, 149) ₽',
                description='Результат: «3 ключа по 149 ₽ — всего 447 ₽».',
            ),
            UsageExample(
                example='Аренда 2 аккаунтов на 7 дней: ${expression_call_key}(2, 7, 50) ₽',
                description=(
                    'Результат: «Аренда 2 аккаунтов на 7 дней: 700 ₽».\n'
                    'Здесь 2 — количество аккаунтов, 7 — количество дней, 50 — цена за день.'
                ),
            ),
            UsageExample(
                example='${expression_call_key}(0.5, 3)',
                description='Результат: «1.5».',
            ),
        ],
    ),
)
async def multiply(_: TraitsContainer, *numbers: Any) -> Decimal:
    return _result(math.prod((_number(i) for i in numbers), start=Decimal(1)))


@_mgr.register(call_key='div', category=CATEGORY_PATH)
@expression(
    docs=ExpressionDocs(
        name='Деление',
        overview='Делит первое число на второе.',
        args_docs={
            'a': ArgDocs(
                name='Что разделить',
                key='a',
                overview='Число, которое делят.',
                possible_values='Любое число',
            ),
            'b': ArgDocs(
                name='На сколько разделить',
                key='b',
                overview='Число, на которое делят. На ноль делить нельзя.',
                possible_values='Любое число, кроме 0',
            ),
        },
        usage_examples=[
            UsageExample(
                example='${expression_call_key}(900, 30)',
                description='Результат: «30».',
            ),
            UsageExample(
                example=(
                    'Подписка на 30 дней за 450 ₽ — всего ${expression_call_key}(450, 30) ₽ в день'
                ),
                description='Результат: «Подписка на 30 дней за 450 ₽ — всего 15 ₽ в день».',
            ),
            UsageExample(
                example='${expression_call_key}(100, 3)',
                description=(
                    'Результат: «33.33333333333333333333333333».\n'
                    'Если числа не делятся нацело, результат может быть очень длинным.'
                ),
            ),
            UsageExample(
                example='$round(${expression_call_key}(100, 3), 2)',
                description=(
                    'Результат: «33.33».\n$round округляет результат до двух знаков после точки.'
                ),
            ),
        ],
    ),
)
async def divide(_: TraitsContainer, a: Any, b: Any) -> Decimal:
    dividend, divisor = _number(a), _number(b)
    if not divisor:
        raise ValueError('На ноль делить нельзя.')
    # Not rounded with `_result`, otherwise 100 / 3 * 3 would not be 100.
    return (dividend / divisor).normalize() + 0


@_mgr.register(call_key='mod', category=CATEGORY_PATH)
@expression(
    docs=ExpressionDocs(
        name='Остаток от деления',
        overview=(
            'Показывает, сколько останется, если разделить первое число на второе нацело. '
            'Например, в 130 минутах 2 полных часа и ещё 10 минут: 10 и есть остаток.'
        ),
        args_docs={
            'a': ArgDocs(
                name='Что разделить',
                key='a',
                overview='Число, которое делят.',
                possible_values='Любое число',
            ),
            'b': ArgDocs(
                name='На сколько разделить',
                key='b',
                overview='Число, на которое делят. На ноль делить нельзя.',
                possible_values='Любое число, кроме 0',
            ),
        },
        usage_examples=[
            UsageExample(
                example='${expression_call_key}(130, 60)',
                description='Результат: «10».',
            ),
            UsageExample(
                example='Аренда на $floor($div(130, 60)) ч ${expression_call_key}(130, 60) мин',
                description=(
                    'Результат: «Аренда на 2 ч 10 мин».\n'
                    '$div и $floor считают полные часы, а ${expression_call_key} — '
                    'оставшиеся минуты.'
                ),
            ),
            UsageExample(
                example='${expression_call_key}(120, 60)',
                description='Результат: «0».\n120 делится на 60 нацело, остатка нет.',
            ),
            UsageExample(
                example='${expression_call_key}(45, 60)',
                description=(
                    'Результат: «45».\n'
                    'Первое число меньше второго, поэтому оно целиком остаётся в остатке.'
                ),
            ),
        ],
    ),
)
async def remainder(_: TraitsContainer, a: Any, b: Any) -> Decimal:
    dividend, divisor = _number(a), _number(b)
    if not divisor:
        raise ValueError('На ноль делить нельзя.')
    return _result(dividend % divisor)


@_mgr.register(call_key='percent', category=CATEGORY_PATH)
@expression(
    docs=ExpressionDocs(
        name='Процент от числа',
        overview='Считает указанный процент от числа.',
        args_docs={
            'value': ArgDocs(
                name='Число',
                key='value',
                overview='Число, от которого нужно посчитать процент.',
                possible_values='Любое число',
            ),
            'percent': ArgDocs(
                name='Процент',
                key='percent',
                overview='Сколько процентов посчитать. Указывается без знака «%».',
                possible_values='Любое число',
            ),
        },
        usage_examples=[
            UsageExample(
                example='${expression_call_key}(500, 10)',
                description='Результат: «50».',
            ),
            UsageExample(
                example='Кэшбэк на следующий заказ: ${expression_call_key}(1200, 5) ₽',
                description='Результат: «Кэшбэк на следующий заказ: 60 ₽».',
            ),
            UsageExample(
                example='Цена с наценкой 10%: $sum(500, ${expression_call_key}(500, 10)) ₽',
                description=(
                    'Результат: «Цена с наценкой 10%: 550 ₽».\n$sum прибавляет к цене 10% от неё.'
                ),
            ),
            UsageExample(
                example='${expression_call_key}(200, 150)',
                description=(
                    'Результат: «300».\n'
                    'Если процентов больше 100, результат будет больше самого числа.'
                ),
            ),
        ],
    ),
)
async def percent_of(_: TraitsContainer, value: Any, percent: Any) -> Decimal:
    return _result(_number(value) * _number(percent) / 100)


@_mgr.register(call_key='discount', category=CATEGORY_PATH)
@expression(
    docs=ExpressionDocs(
        name='Цена со скидкой',
        overview='Уменьшает цену на указанный процент.',
        args_docs={
            'price': ArgDocs(
                name='Цена',
                key='price',
                overview='Цена без скидки.',
                possible_values='Любое число',
            ),
            'percent': ArgDocs(
                name='Скидка',
                key='percent',
                overview='Размер скидки в процентах. Указывается без знака «%».',
                possible_values='Число от 0 до 100',
            ),
        },
        usage_examples=[
            UsageExample(
                example='${expression_call_key}(500, 10)',
                description='Результат: «450».',
            ),
            UsageExample(
                example=(
                    'Для постоянных клиентов: ${expression_call_key}(1500, 15) ₽ вместо 1500 ₽'
                ),
                description='Результат: «Для постоянных клиентов: 1275 ₽ вместо 1500 ₽».',
            ),
            UsageExample(
                example='${expression_call_key}(99, 15)',
                description='Результат: «84.15».\nЦена со скидкой может получиться с копейками.',
            ),
            UsageExample(
                example='$round(${expression_call_key}(99, 15))',
                description='Результат: «84».\n$round округляет цену до целых рублей.',
            ),
        ],
    ),
)
async def discount(_: TraitsContainer, price: Any, percent: Any) -> Decimal:
    percent = _number(percent)
    if not 0 <= percent <= 100:
        raise ValueError('Скидка должна быть от 0 до 100 процентов.')
    return _result(_number(price) * (100 - percent) / 100)


@_mgr.register(call_key='round', category=CATEGORY_PATH)
@expression(
    docs=ExpressionDocs(
        name='Округление',
        overview=(
            'Округляет число до ближайшего. Если число ровно посередине, округляет в большую '
            'сторону: 2.5 превратится в 3.'
        ),
        args_docs={
            'value': ArgDocs(
                name='Число',
                key='value',
                overview='Число, которое нужно округлить.',
                possible_values='Любое число',
            ),
            'digits': ArgDocs(
                name='Знаки после точки',
                key='digits',
                overview=(
                    'Сколько знаков оставить после точки. Если не указать, '
                    'число округлится до целого.'
                ),
                possible_values='Целое число',
                default='0',
            ),
        },
        usage_examples=[
            UsageExample(
                example='${expression_call_key}(16.7)',
                description='Результат: «17».',
            ),
            UsageExample(
                example='${expression_call_key}(16.6333, 2)',
                description='Результат: «16.63».',
            ),
            UsageExample(
                example=(
                    '30 дней за 499 ₽ — это ${expression_call_key}($div(499, 30), 2) ₽ в день'
                ),
                description=(
                    'Результат: «30 дней за 499 ₽ — это 16.63 ₽ в день».\n'
                    '$div делит цену на количество дней, а ${expression_call_key} '
                    'оставляет в ней только копейки.'
                ),
            ),
            UsageExample(
                example='${expression_call_key}(49.999, 2)',
                description='Результат: «50».\nЛишние нули после точки не показываются.',
            ),
            UsageExample(
                example='${expression_call_key}(1370, -2)',
                description=(
                    'Результат: «1400».\n'
                    'Отрицательное количество знаков округляет до десятков (-1), сотен (-2), '
                    'тысяч (-3) и так далее.'
                ),
            ),
        ],
    ),
)
async def round_number(_: TraitsContainer, value: Any, digits: Any = 0) -> Decimal:
    step = Decimal(1).scaleb(-int(_number(digits)))
    return _result(_number(value).quantize(step, ROUND_HALF_UP))


@_mgr.register(call_key='floor', category=CATEGORY_PATH)
@expression(
    docs=ExpressionDocs(
        name='Округление вниз',
        overview='Округляет число до целого в меньшую сторону. Например, 9.99 превратится в 9.',
        args_docs={
            'value': ArgDocs(
                name='Число',
                key='value',
                overview='Число, которое нужно округлить.',
                possible_values='Любое число',
            ),
        },
        usage_examples=[
            UsageExample(
                example='${expression_call_key}(9.99)',
                description='Результат: «9».',
            ),
            UsageExample(
                example=(
                    'На 1000 ₽ можно купить ключей: ${expression_call_key}($div(1000, 149)) шт.'
                ),
                description=(
                    'Результат: «На 1000 ₽ можно купить ключей: 6 шт.»\n'
                    'Денег хватает на 6.71 ключа, но купить можно только 6 целых.'
                ),
            ),
            UsageExample(
                example='${expression_call_key}(-2.5)',
                description='Результат: «-3».\n-3 меньше, чем -2.5.',
            ),
        ],
    ),
)
async def round_down(_: TraitsContainer, value: Any) -> int:
    return math.floor(_number(value))


@_mgr.register(call_key='ceil', category=CATEGORY_PATH)
@expression(
    docs=ExpressionDocs(
        name='Округление вверх',
        overview='Округляет число до целого в большую сторону. Например, 4.1 превратится в 5.',
        args_docs={
            'value': ArgDocs(
                name='Число',
                key='value',
                overview='Число, которое нужно округлить.',
                possible_values='Любое число',
            ),
        },
        usage_examples=[
            UsageExample(
                example='${expression_call_key}(4.1)',
                description='Результат: «5».',
            ),
            UsageExample(
                example=(
                    'Для прокачки на 50 уровней нужно заказов: '
                    '${expression_call_key}($div(50, 15))'
                ),
                description=(
                    'Результат: «Для прокачки на 50 уровней нужно заказов: 4».\n'
                    'В одном заказе 15 уровней. Трёх заказов не хватит, поэтому нужен четвёртый.'
                ),
            ),
            UsageExample(
                example='${expression_call_key}(5)',
                description='Результат: «5».\nЦелое число не меняется.',
            ),
        ],
    ),
)
async def round_up(_: TraitsContainer, value: Any) -> int:
    return math.ceil(_number(value))


@_mgr.register(call_key='min', category=CATEGORY_PATH)
@expression(
    docs=ExpressionDocs(
        name='Наименьшее число',
        overview='Выбирает самое маленькое из указанных чисел.',
        args_docs={
            'numbers': ArgDocs(
                name='Числа',
                key='numbers',
                overview='Числа, из которых нужно выбрать. Их может быть сколько угодно.',
                possible_values='Любые числа',
                kind='variadic',
            ),
        },
        usage_examples=[
            UsageExample(
                example='${expression_call_key}(5, 3, 8)',
                description='Результат: «3».',
            ),
            UsageExample(
                example='Скидка за 7 покупок: ${expression_call_key}($mul(7, 3), 15)%',
                description=(
                    'Результат: «Скидка за 7 покупок: 15%».\n'
                    'За каждую покупку даётся 3%, но не больше 15%. За 7 покупок вышел бы 21%, '
                    'поэтому выбрано 15.'
                ),
            ),
            UsageExample(
                example='${expression_call_key}(-10, 2)',
                description='Результат: «-10».\nОтрицательные числа меньше положительных.',
            ),
        ],
    ),
)
async def minimum(_: TraitsContainer, *numbers: Any) -> Decimal:
    if not numbers:
        raise ValueError('Нужно указать хотя бы одно число.')
    return _result(min(_number(i) for i in numbers))


@_mgr.register(call_key='max', category=CATEGORY_PATH)
@expression(
    docs=ExpressionDocs(
        name='Наибольшее число',
        overview='Выбирает самое большое из указанных чисел.',
        args_docs={
            'numbers': ArgDocs(
                name='Числа',
                key='numbers',
                overview='Числа, из которых нужно выбрать. Их может быть сколько угодно.',
                possible_values='Любые числа',
                kind='variadic',
            ),
        },
        usage_examples=[
            UsageExample(
                example='${expression_call_key}(5, 3, 8)',
                description='Результат: «8».',
            ),
            UsageExample(
                example='Цена с учётом скидки: ${expression_call_key}($sub(120, 50), 100) ₽',
                description=(
                    'Результат: «Цена с учётом скидки: 100 ₽».\n'
                    'Скидка — 50 ₽, но цена не может быть ниже 100 ₽.'
                ),
            ),
            UsageExample(
                example='Осталось ключей: ${expression_call_key}($sub(10, 12), 0)',
                description=(
                    'Результат: «Осталось ключей: 0».\n'
                    'Без ${expression_call_key} получилось бы «-2».'
                ),
            ),
        ],
    ),
)
async def maximum(_: TraitsContainer, *numbers: Any) -> Decimal:
    if not numbers:
        raise ValueError('Нужно указать хотя бы одно число.')
    return _result(max(_number(i) for i in numbers))


@_mgr.register(call_key='format_num', category=CATEGORY_PATH)
@expression(
    docs=ExpressionDocs(
        name='Число с пробелами',
        overview='Разделяет тысячи пробелами. Например, 1500000 превратится в 1 500 000.',
        args_docs={
            'value': ArgDocs(
                name='Число',
                key='value',
                overview='Число, в которое нужно добавить пробелы.',
                possible_values='Любое число',
            ),
        },
        usage_examples=[
            UsageExample(
                example='${expression_call_key}(1500000)',
                description='Результат: «1 500 000».',
            ),
            UsageExample(
                example='Вы получите ${expression_call_key}($mul(3, 250000)) золота',
                description=(
                    'Результат: «Вы получите 750 000 золота».\n'
                    '$mul считает золото за 3 набора по 250000.'
                ),
            ),
            UsageExample(
                example='${expression_call_key}(12500.75)',
                description='Результат: «12 500.75».\nЦифры после точки не разделяются.',
            ),
            UsageExample(
                example='${expression_call_key}(500)',
                description='Результат: «500».\nВ числах меньше тысячи пробелы не нужны.',
            ),
        ],
    ),
)
async def format_number(_: TraitsContainer, value: Any) -> str:
    return f'{_result(_number(value)):,f}'.replace(',', ' ')
