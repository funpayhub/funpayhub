from __future__ import annotations

import re
import math
import random
from typing import Any
from decimal import Decimal
from datetime import UTC, datetime, timezone, timedelta
from zoneinfo import ZoneInfo

from conclave.platform.expressions.docs import ArgDocs, UsageExample, ExpressionDocs
from conclave.platform.expressions.traits import TraitsContainer
from conclave.platform.expressions.manager import ExpressionsManager
from conclave.platform.expressions.definition import expression

from .math import _number, _result


_mgr = ExpressionsManager()
CATEGORY_PATH = ('app-expressions-categories-other',)

TIME_MODES = {
    'time': '%H:%M',
    'fulltime': '%H:%M:%S',
    'date': '%d.%m',
    'fulldate': '%d.%m.%Y',
    'datetime': '%H:%M %d.%m',
    'fulldatetime': '%H:%M:%S %d.%m.%Y',
}
DELTA_UNITS = {'d': 'days', 'h': 'hours', 'm': 'minutes', 's': 'seconds'}

DEFAULT_GREETINGS = (
    ('05:00', 'Доброй ночи'),
    ('12:00', 'Доброе утро'),
    ('18:00', 'Добрый день'),
    ('23:00', 'Добрый вечер'),
)


def _time_zone(tz: Any) -> timezone | ZoneInfo | None:
    """Converts ``+3``, ``UTC+3`` or ``Europe/Moscow`` to a time zone.

    ``None`` is the time zone of the computer.
    """
    if tz is None:
        return None

    try:
        if match := re.fullmatch(r'(?:UTC)?([+-]?)(\d{1,2})(?::(\d{2}))?', str(tz)):
            sign, hours, minutes = match.groups(default='0')
            offset = timedelta(hours=int(hours), minutes=int(minutes))
            return timezone(-offset if sign == '-' else offset)
        return ZoneInfo(str(tz))
    except (KeyError, ValueError, OSError) as e:
        raise ValueError(f'Неверный часовой пояс: {tz!r}.') from e


@_mgr.register(call_key='random_num', category=CATEGORY_PATH)
@expression(
    docs=ExpressionDocs(
        name='Случайное число',
        overview=(
            'Выбирает случайное число в указанных границах. Границы можно указать в любом порядке.'
        ),
        args_docs={
            'min': ArgDocs(
                name='Первая граница',
                key='min',
                overview='Одна из границ. Это число тоже может выпасть.',
                possible_values='Любое число',
            ),
            'max': ArgDocs(
                name='Вторая граница',
                key='max',
                overview='Другая граница. Это число тоже может выпасть.',
                possible_values='Любое число',
            ),
            'precision': ArgDocs(
                name='Знаки после точки',
                key='precision',
                overview=(
                    'Сколько знаков после точки может быть у числа. '
                    'Если не указать, число будет целым.'
                ),
                possible_values='Целое число',
                default='0',
            ),
        },
        usage_examples=[
            UsageExample(
                example='${expression_call_key}(1, 100)',
                description=(
                    'Результат: «42».\n'
                    'Число каждый раз выбирается случайно. 1 и 100 тоже могут выпасть.'
                ),
            ),
            UsageExample(
                example='Ваша скидка на следующий заказ: ${expression_call_key}(5, 15)%',
                description=(
                    'Результат: «Ваша скидка на следующий заказ: 12%».\n'
                    'Число каждый раз выбирается случайно.'
                ),
            ),
            UsageExample(
                example='${expression_call_key}(1, 5, 2)',
                description=(
                    'Результат: «3.47».\n'
                    'Число каждый раз выбирается случайно. '
                    'Лишние нули после точки не показываются: вместо «3.50» будет «3.5».'
                ),
            ),
            UsageExample(
                example='${expression_call_key}(100, 1)',
                description=(
                    'Результат: «42».\n'
                    'Число каждый раз выбирается случайно. '
                    'Порядок границ не важен: это то же самое, что и (1, 100).'
                ),
            ),
            UsageExample(
                example='Вы выбросили ${expression_call_key}(1, 6) и ${expression_call_key}(1, 6)',
                description=(
                    'Результат: «Вы выбросили 3 и 5».\n'
                    'Каждое из двух чисел выбирается случайно и отдельно от другого.'
                ),
            ),
        ],
    ),
)
async def random_number(_: TraitsContainer, min: Any, max: Any, precision: Any = 0) -> Decimal:
    low, high = sorted((_number(min), _number(max)))

    # Choose a whole number of steps: with precision 2 the step is 0.01.
    step = Decimal(1).scaleb(-int(_number(precision)))
    first, last = math.ceil(low / step), math.floor(high / step)
    if first > last:
        raise ValueError('В этих границах нет числа с таким количеством знаков после точки.')
    return _result(random.randint(first, last) * step)


@_mgr.register(call_key='random_choice', category=CATEGORY_PATH)
@expression(
    docs=ExpressionDocs(
        name='Случайный вариант',
        overview='Выбирает один случайный вариант из указанных. Шансы у всех вариантов равны.',
        args_docs={
            'items': ArgDocs(
                name='Варианты',
                key='items',
                overview='Варианты, из которых нужно выбрать. Их может быть сколько угодно.',
                possible_values='Любые значения',
                kind='variadic',
            ),
        },
        usage_examples=[
            UsageExample(
                example='${expression_call_key}(Орёл, Решка)',
                description='Результат: «Орёл».\nВариант каждый раз выбирается случайно.',
            ),
            UsageExample(
                example=(
                    '${expression_call_key}(Привет, Здравствуйте, Добрый день)! Спасибо за заказ'
                ),
                description=(
                    'Результат: «Добрый день! Спасибо за заказ».\n'
                    'Вариант каждый раз выбирается случайно.'
                ),
            ),
            UsageExample(
                example='Ваш приз: ${expression_call_key}(скидка 5%, скидка 5%, скидка 20%)',
                description=(
                    'Результат: «Ваш приз: скидка 5%».\n'
                    'Вариант каждый раз выбирается случайно. '
                    'Если его повторить, он будет выпадать чаще: '
                    'здесь скидка 5% выпадает в два раза чаще, чем 20%.'
                ),
            ),
        ],
    ),
)
async def random_choice(_: TraitsContainer, *items: Any) -> Any:
    if not items:
        raise ValueError('Нужно указать хотя бы один вариант.')
    return random.choice(items)


@_mgr.register(call_key='time', category=CATEGORY_PATH)
@expression(
    docs=ExpressionDocs(
        name='Время и дата',
        overview=(
            'Показывает текущее время, дату или всё вместе в выбранном формате. '
            'Может показать и время в прошлом или будущем, например через 3 часа.'
        ),
        args_docs={
            'mode': ArgDocs(
                name='Формат',
                key='mode',
                overview='В каком виде показать время и дату.',
                possible_values={
                    'time': 'Часы и минуты: 14:05',
                    'fulltime': 'Часы, минуты и секунды: 14:05:30',
                    'date': 'День и месяц: 09.05',
                    'fulldate': 'День, месяц и год: 09.05.2026',
                    'datetime': 'Время, день и месяц: 14:05 09.05',
                    'fulldatetime': 'Время с секундами и полная дата: 14:05:30 09.05.2026',
                    'Свой формат': (
                        'Любой текст с обозначениями, например %d.%m в %H:%M. '
                        'Основные обозначения:\n'
                        '%H — часы\n'
                        '%M — минуты\n'
                        '%S — секунды\n'
                        '%d — день\n'
                        '%m — месяц\n'
                        '%Y — год\n'
                        'Все обозначения (на английском): '
                        'https://docs.python.org/3/library/datetime.html#format-codes'
                    ),
                },
                default='time',
            ),
            'delta': ArgDocs(
                name='Сдвиг',
                key='delta',
                overview=(
                    'Сколько времени прибавить к текущему. '
                    'Чтобы вычесть, поставьте в начале минус: он относится ко всему сдвигу. '
                    'Обозначения:\n'
                    'd — дни\n'
                    'h — часы\n'
                    'm — минуты\n'
                    's — секунды'
                ),
                possible_values='Одно или несколько чисел с обозначениями: 3h, 1d 12h, -30m',
                default='0s',
                kind='keyword_only',
            ),
            'tz': ArgDocs(
                name='Часовой пояс',
                key='tz',
                overview=(
                    'Часовой пояс, в котором нужно показать время. Можно указать разницу с UTC '
                    'или название. Например, для Москвы это +3 или Europe/Moscow. '
                    'Если не указать, используется часовой пояс компьютера, '
                    'на котором запущен Conclave.'
                ),
                possible_values='Разница с UTC или название часового пояса',
                kind='keyword_only',
                required=False,
            ),
        },
        usage_examples=[
            UsageExample(
                example='${expression_call_key}',
                description='Результат: «14:05».\nЗависит от текущего времени.',
            ),
            UsageExample(
                example='Заказ принят ${expression_call_key}(fulldate)',
                description=('Результат: «Заказ принят 09.05.2026».\nЗависит от текущей даты.'),
            ),
            UsageExample(
                example='${expression_call_key}("%d.%m в %H:%M")',
                description=(
                    'Результат: «09.05 в 14:05».\n'
                    'Зависит от текущего времени. Это пример своего формата.'
                ),
            ),
            UsageExample(
                example='Сейчас ${expression_call_key}("%H") ч ${expression_call_key}("%M") мин',
                description=(
                    'Результат: «Сейчас 09 ч 05 мин».\n'
                    'Зависит от текущего времени. '
                    'Если в числе одна цифра, перед ней ставится ноль.'
                ),
            ),
            UsageExample(
                example='Аренда до ${expression_call_key}(delta=3h)',
                description=(
                    'Результат: «Аренда до 17:05».\n'
                    'Зависит от текущего времени: '
                    'если сейчас 14:05, через 3 часа будет 17:05.'
                ),
            ),
            UsageExample(
                example='Гарантия до ${expression_call_key}(fulldate, delta=30d)',
                description=(
                    'Результат: «Гарантия до 08.06.2026».\n'
                    'Зависит от текущей даты: '
                    'если сегодня 09.05.2026, через 30 дней будет 08.06.2026.'
                ),
            ),
            UsageExample(
                example='${expression_call_key}(delta=-1h 30m)',
                description=(
                    'Результат: «12:35».\n'
                    'Зависит от текущего времени: '
                    'если сейчас 14:05, 1 час 30 минут назад было 12:35.'
                ),
            ),
            UsageExample(
                example='Сейчас в Москве ${expression_call_key}(tz=+3)',
                description=(
                    'Результат: «Сейчас в Москве 14:05».\nЗависит от текущего времени в Москве.'
                ),
            ),
        ],
    ),
)
async def current_time(
    _: TraitsContainer,
    mode: Any = 'time',
    *,
    delta: Any = '0s',
    tz: Any = None,
) -> str:
    mode, delta = str(mode), str(delta).strip()

    if not re.fullmatch(r'[+-]?(\s*\d+\s*[dhms])+', delta):
        raise ValueError(f'Неверный сдвиг времени: {delta!r}. Пример: 1d 12h.')

    try:
        shift = sum(
            (
                timedelta(**{DELTA_UNITS[unit]: int(amount)})
                for amount, unit in re.findall(r'(\d+)\s*([dhms])', delta)
            ),
            timedelta(),
        )
        moment = datetime.now(UTC) + (-shift if delta.startswith('-') else shift)
        moment = moment.astimezone(_time_zone(tz))
    except (OverflowError, OSError) as e:
        raise ValueError(f'Слишком большой сдвиг времени: {delta!r}.') from e

    try:
        return moment.strftime(TIME_MODES.get(mode, mode))
    except ValueError as e:
        raise ValueError(f'Неверный формат времени: {mode!r}.') from e


@_mgr.register(call_key='greeting', category=CATEGORY_PATH)
@expression(
    docs=ExpressionDocs(
        name='Приветствие',
        overview=(
            'Выбирает приветствие по текущему времени. '
            'Если ничего не указать, используются стандартные приветствия:\n'
            'с 05:00 до 12:00 — «Доброе утро»\n'
            'с 12:00 до 18:00 — «Добрый день»\n'
            'с 18:00 до 23:00 — «Добрый вечер»\n'
            'с 23:00 до 05:00 — «Доброй ночи»'
        ),
        args_docs={
            'pairs': ArgDocs(
                name='Свои приветствия',
                key='pairs',
                overview=(
                    'Пары из времени и приветствия. Приветствие используется до указанного '
                    'времени, а затем его сменяет следующее. После самого позднего времени '
                    'снова используется самое раннее приветствие. '
                    'Пар может быть сколько угодно, порядок не важен.'
                ),
                possible_values=(
                    'Пары вида ["12:00", Доброе утро]. Время — в формате HH:MM или HH:MM:SS'
                ),
                kind='variadic',
                required=False,
            ),
            'tz': ArgDocs(
                name='Часовой пояс',
                key='tz',
                overview=(
                    'Часовой пояс, по времени которого выбирается приветствие. Можно указать '
                    'разницу с UTC или название. Например, для Москвы это +3 или Europe/Moscow. '
                    'Если не указать, используется часовой пояс компьютера, '
                    'на котором запущен Conclave.'
                ),
                possible_values='Разница с UTC или название часового пояса',
                kind='keyword_only',
                required=False,
            ),
        },
        usage_examples=[
            UsageExample(
                example='${expression_call_key}',
                description=(
                    'Результат: «Добрый день».\n'
                    'Зависит от текущего времени: '
                    'этот вариант используется с 12:00 до 18:00.'
                ),
            ),
            UsageExample(
                example='${expression_call_key}! Спасибо за заказ',
                description=(
                    'Результат: «Добрый день! Спасибо за заказ».\nЗависит от текущего времени.'
                ),
            ),
            UsageExample(
                example='${expression_call_key}(["12:00", Доброе утро], ["00:00", Добрый день])',
                description=(
                    'Результат: «Добрый день».\n'
                    'Зависит от текущего времени: '
                    'с 00:00 до 12:00 будет «Доброе утро», а с 12:00 до 00:00 — «Добрый день».'
                ),
            ),
            UsageExample(
                example=(
                    '${expression_call_key}(["09:00", Отвечу после 9 утра], ["21:00", Я на связи])'
                ),
                description=(
                    'Результат: «Я на связи».\n'
                    'Зависит от текущего времени: '
                    'с 09:00 до 21:00 будет «Я на связи», '
                    'а с 21:00 до 09:00 следующего дня — «Отвечу после 9 утра».'
                ),
            ),
            UsageExample(
                example='${expression_call_key}(tz=+3)! Спасибо за заказ',
                description=(
                    'Результат: «Добрый день! Спасибо за заказ».\n'
                    'Зависит от текущего времени в Москве.'
                ),
            ),
        ],
    ),
)
async def greeting(_: TraitsContainer, *pairs: Any, tz: Any = None) -> Any:
    greetings = []
    for pair in pairs or DEFAULT_GREETINGS:
        if not isinstance(pair, (tuple, list)) or len(pair) != 2:
            raise ValueError(f'Нужна пара из времени и приветствия, а не {pair!r}.')

        until, text = str(pair[0]), pair[1]
        time_format = '%H:%M:%S' if until.count(':') == 2 else '%H:%M'
        try:
            greetings.append((datetime.strptime(until, time_format).time(), text))
        except ValueError as e:
            raise ValueError(
                f'Неверное время: {until!r}. Нужен формат HH:MM или HH:MM:SS.',
            ) from e

    greetings.sort(key=lambda i: i[0])
    now = datetime.now(_time_zone(tz)).time()
    # After the latest time, the earliest greeting is used: its time comes the next day.
    return next((text for until, text in greetings if now < until), greetings[0][1])
