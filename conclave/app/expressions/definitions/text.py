from __future__ import annotations

from typing import Any

from conclave.platform.expressions.docs import ArgDocs, UsageExample, ExpressionDocs
from conclave.platform.expressions.traits import TraitsContainer
from conclave.platform.expressions.manager import ExpressionsManager
from conclave.platform.expressions.definition import expression


_mgr = ExpressionsManager()
CATEGORY_PATH = ('app-expressions-categories-text',)


@_mgr.register(call_key='upper', category=CATEGORY_PATH)
@expression(
    docs=ExpressionDocs(
        name='Заглавные буквы',
        overview='Делает все буквы в тексте заглавными. Например, «привет» превратится в «ПРИВЕТ».',
        args_docs={
            'value': ArgDocs(
                name='Текст',
                key='value',
                overview='Текст, буквы в котором нужно сделать заглавными.',
                possible_values='Любой текст',
            ),
        },
        usage_examples=[
            UsageExample(
                example='${expression_call_key}(спасибо за заказ)',
                description='Результат: «СПАСИБО ЗА ЗАКАЗ».',
            ),
            UsageExample(
                example='Здравствуйте! ${expression_call_key}(спасибо) за заказ',
                description='Результат: «Здравствуйте! СПАСИБО за заказ».',
            ),
        ],
    ),
)
async def upper_case(_: TraitsContainer, value: Any) -> str:
    return str(value).upper()


@_mgr.register(call_key='lower', category=CATEGORY_PATH)
@expression(
    docs=ExpressionDocs(
        name='Строчные буквы',
        overview='Делает все буквы в тексте строчными. Например, «ПРИВЕТ» превратится в «привет».',
        args_docs={
            'value': ArgDocs(
                name='Текст',
                key='value',
                overview='Текст, буквы в котором нужно сделать строчными.',
                possible_values='Любой текст',
            ),
        },
        usage_examples=[
            UsageExample(
                example='${expression_call_key}(СПАСИБО ЗА ЗАКАЗ)',
                description='Результат: «спасибо за заказ».',
            ),
            UsageExample(
                example='Здравствуйте! ${expression_call_key}(СПАСИБО) за заказ',
                description='Результат: «Здравствуйте! спасибо за заказ».',
            ),
        ],
    ),
)
async def lower_case(_: TraitsContainer, value: Any) -> str:
    return str(value).lower()


@_mgr.register(call_key='cap', category=CATEGORY_PATH)
@expression(
    docs=ExpressionDocs(
        name='Первая заглавная',
        overview=(
            'Делает первую букву текста заглавной, а все остальные — строчными. '
            'Например, «пРИВЕТ» превратится в «Привет».'
        ),
        args_docs={
            'value': ArgDocs(
                name='Текст',
                key='value',
                overview='Текст, который нужно начать с заглавной буквы.',
                possible_values='Любой текст',
            ),
        },
        usage_examples=[
            UsageExample(
                example='${expression_call_key}(спасибо за заказ)',
                description='Результат: «Спасибо за заказ».',
            ),
            UsageExample(
                example='${expression_call_key}(СПАСИБО ЗА ЗАКАЗ)',
                description='Результат: «Спасибо за заказ».',
            ),
        ],
    ),
)
async def capitalize(_: TraitsContainer, value: Any) -> str:
    return str(value).capitalize()


@_mgr.register(call_key='trim', category=CATEGORY_PATH)
@expression(
    docs=ExpressionDocs(
        name='Обрезка текста',
        overview=(
            'Оставляет только начало текста, а остальное убирает. '
            'Если текст и так короткий, он не изменится.'
        ),
        args_docs={
            'value': ArgDocs(
                name='Текст',
                key='value',
                overview='Текст, который нужно обрезать.',
                possible_values='Любой текст',
            ),
            'max_size': ArgDocs(
                name='Длина',
                key='max_size',
                overview=(
                    'Сколько символов оставить. Пробелы и знаки препинания тоже считаются. '
                    'Если указать 0 или меньше, текст получится пустым.'
                ),
                possible_values='Целое число',
            ),
        },
        usage_examples=[
            UsageExample(
                example='${expression_call_key}(Аккаунт Steam с играми, 13)',
                description='Результат: «Аккаунт Steam».',
            ),
            UsageExample(
                example='${expression_call_key}(Привет, 10)',
                description=(
                    'Текст короче 10 символов, поэтому он не изменится. Результат: «Привет».'
                ),
            ),
        ],
    ),
)
async def truncate(_: TraitsContainer, value: Any, max_size: int) -> str:
    try:
        max_size = int(max_size)
    except (TypeError, ValueError) as e:
        raise ValueError('Не удалось преобразовать `max_size` в целое число.') from e

    if max_size <= 0:
        return ''

    return str(value)[:max_size]


@_mgr.register(call_key='replace', category=CATEGORY_PATH)
@expression(
    docs=ExpressionDocs(
        name='Замена текста',
        overview=(
            'Находит в тексте нужные слова или символы и заменяет их другими. '
            'Заменяются все совпадения, а не только первое.'
        ),
        args_docs={
            'value': ArgDocs(
                name='Текст',
                key='value',
                overview='Текст, в котором нужно сделать замену.',
                possible_values='Любой текст',
            ),
            'old': ArgDocs(
                name='Что заменить',
                key='old',
                overview=(
                    'Слово, фраза или символ, которые нужно найти. '
                    'Заглавные и строчные буквы различаются: «Steam» и «steam» — разные слова.'
                ),
                possible_values='Любой текст',
            ),
            'new': ArgDocs(
                name='На что заменить',
                key='new',
                overview=(
                    'Текст, который появится вместо найденного. '
                    'Если оставить его пустым, найденное просто удалится.'
                ),
                possible_values='Любой текст, в том числе пустой',
            ),
        },
        usage_examples=[
            UsageExample(
                example='${expression_call_key}(Ключ Steam, Steam, Epic Games)',
                description='Результат: «Ключ Epic Games».',
            ),
            UsageExample(
                example='${expression_call_key}("[АВТО] Ключ Steam", "[АВТО] ", "")',
                description='Убирает пометку «[АВТО]». Результат: «Ключ Steam».',
            ),
        ],
    ),
)
async def replace(_: TraitsContainer, value: Any, old: str, new: str) -> str:
    value, old = str(value), str(old)
    if not old:
        return value
    return value.replace(old, str(new))


@_mgr.register(call_key='join', category=CATEGORY_PATH)
@expression(
    docs=ExpressionDocs(
        name='Объединение текстов',
        overview=(
            'Собирает несколько текстов в один и ставит между ними разделитель, '
            'например запятую. В начале и в конце разделителя не будет.'
        ),
        args_docs={
            'sep': ArgDocs(
                name='Разделитель',
                key='sep',
                overview='Что поставить между текстами.',
                possible_values='Любой текст',
                kind='positional_only',
            ),
            'items': ArgDocs(
                name='Тексты',
                key='items',
                overview='Тексты, которые нужно объединить. Их может быть сколько угодно.',
                possible_values='Любые тексты',
                kind='variadic',
            ),
        },
        usage_examples=[
            UsageExample(
                example='${expression_call_key}(", ", Steam, Epic Games, Origin)',
                description='Результат: «Steam, Epic Games, Origin».',
            ),
            UsageExample(
                example='${expression_call_key}(" | ", Аккаунт, 100 lvl, EU)',
                description='Результат: «Аккаунт | 100 lvl | EU».',
            ),
        ],
    ),
)
async def join(_: TraitsContainer, sep: Any, *items: Any) -> str:
    return str(sep).join(str(i) for i in items)


@_mgr.register(call_key='plural', category=CATEGORY_PATH)
@expression(
    docs=ExpressionDocs(
        name='Форма слова по числу',
        overview=(
            'Выбирает форму слова, которая подходит к числу: 1 товар, 2 товара, 5 товаров. '
            'Само число в результат не входит.'
        ),
        args_docs={
            'amount': ArgDocs(
                name='Число',
                key='amount',
                overview='Число, к которому относится слово.',
                possible_values='Любое число',
            ),
            'one': ArgDocs(
                name='Форма для 1',
                key='one',
                overview='Форма слова для чисел 1, 21, 31 и так далее. Например, «товар».',
                possible_values='Любой текст',
            ),
            'few': ArgDocs(
                name='Форма для 2–4',
                key='few',
                overview=(
                    'Форма слова для чисел 2–4, 22–24 и так далее, а также для дробных чисел. '
                    'Например, «товара».'
                ),
                possible_values='Любой текст',
            ),
            'many': ArgDocs(
                name='Форма для 5 и больше',
                key='many',
                overview='Форма слова для чисел 0, 5–20, 25–30 и так далее. Например, «товаров».',
                possible_values='Любой текст',
            ),
        },
        usage_examples=[
            UsageExample(
                example='Вы купили 5 ${expression_call_key}(5, товар, товара, товаров)',
                description='Результат: «Вы купили 5 товаров».',
            ),
            UsageExample(
                example='Аренда на 21 ${expression_call_key}(21, день, дня, дней)',
                description='Результат: «Аренда на 21 день».',
            ),
        ],
    ),
)
async def plural(_: TraitsContainer, amount: float, one: str, few: str, many: str) -> str:
    try:
        amount = abs(float(amount))
    except (TypeError, ValueError) as e:
        raise Exception('Не удалось преобразовать `amount` в число.') from e

    if amount % 1:
        return str(few)

    if 11 <= amount % 100 <= 14:
        return str(many)

    if amount % 10 == 1:
        return str(one)

    if 2 <= amount % 10 <= 4:
        return str(few)

    return str(many)
