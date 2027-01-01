from __future__ import annotations

from typing import Literal

from conclave.platform.expressions.docs import ArgDocs, UsageExample, ExpressionDocs
from conclave.platform.expressions.traits import TraitsContainer
from conclave.platform.expressions.manager import ExpressionsManager
from conclave.platform.expressions.definition import expression

from ..traits import FunPayReviewTrait


_mgr = ExpressionsManager({})


@_mgr.register(
    call_key='review',
    category=['app-expressions-categories-event_info'],
    situations=[
        'app-funpay_component-expressions-situations-order',
        'app-funpay_component-expressions-situations-review',
    ],
)
@expression(
    FunPayReviewTrait,
    docs=ExpressionDocs(
        name='Данные FunPay отзыва',
        overview=(
            'Показывает данные отзыва: оценку, текст, имя покупателя, номер и название заказа. '
            'Работает только там, где есть отзыв, например в ответе на новый отзыв. '
            'Если у заказа нет отзыва (например, покупатель его удалил), выражение не сработает.'
        ),
        args_docs={
            'mode': ArgDocs(
                name='Что показать',
                key='mode',
                overview=(
                    'Какие данные отзыва показать. '
                    'Если таких данных нет (например, покупатель не написал текст), '
                    'вместо них будет пустая строка.'
                ),
                possible_values={
                    'rating': 'Оценка (количество звёзд от 1 до 5)',
                    'text': 'Текст отзыва',
                    'reply': 'Ваш ответ на отзыв',
                    'buyer': 'Имя покупателя, оставившего отзыв',
                    'id': 'Номер заказа, к которому относится отзыв',
                    'name': 'Название заказа (краткое описание товара)',
                },
                default='rating',
            ),
        },
        usage_examples=[
            UsageExample(
                example='${expression_call_key}',
                description='Результат: «5».\nЗависит от оценки в отзыве.',
            ),
            UsageExample(
                example='Спасибо за оценку ${expression_call_key}(rating)!',
                description=('Результат: «Спасибо за оценку 5!».\nЗависит от оценки в отзыве.'),
            ),
            UsageExample(
                example='${expression_call_key}(buyer), спасибо за отзыв!',
                description=(
                    'Результат: «Hero123, спасибо за отзыв!».\nЗависит от имени покупателя.'
                ),
            ),
            UsageExample(
                example='Вы написали: «${expression_call_key}(text)»',
                description=(
                    'Результат: «Вы написали: «Всё быстро, спасибо!»».\n'
                    'Зависит от текста отзыва. Если текста нет, останутся только кавычки.'
                ),
            ),
            UsageExample(
                example=(
                    'Отзыв на заказ ${expression_call_key}(id) '
                    '(${expression_call_key}(name)) получен'
                ),
                description=(
                    'Результат: «Отзыв на заказ ABCD1234 (1000 золота) получен».\n'
                    'Зависит от номера и названия заказа.'
                ),
            ),
        ],
    ),
)
async def review_info(
    traits: TraitsContainer,
    mode: Literal['rating', 'text', 'reply', 'buyer', 'id', 'name'] = 'rating',
) -> str | int:
    order = traits[FunPayReviewTrait].order_info
    review = order.review
    if review is None:
        raise ValueError('У заказа нет отзыва.')

    if mode == 'rating':
        return review.rating if review.rating is not None else ''
    if mode == 'text':
        return review.text or ''
    if mode == 'reply':
        return review.reply or ''
    if mode == 'buyer':
        return order.buyer.name
    if mode == 'id':
        return order.order_uid
    if mode == 'name':
        return order.description
    raise ValueError(
        f'Неизвестный режим: {mode!r}. Доступные режимы: rating, text, reply, buyer, id, name.',
    )
