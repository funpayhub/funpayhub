from __future__ import annotations

from typing import Literal
from decimal import Decimal

from conclave.platform.expressions.docs import ArgDocs, UsageExample, ExpressionDocs
from conclave.platform.expressions.traits import TraitsContainer
from conclave.platform.expressions.manager import ExpressionsManager
from conclave.platform.expressions.definition import ExpressionWithRendererProto, expression

from ..traits import FunPayGoodsTrait, FunPayOrderTrait


_mgr = ExpressionsManager({})


@_mgr.register(
    call_key='order',
    category=['app-expressions-categories-event_info'],
    situations=[
        'app-funpay_component-expressions-situations-order',
        'app-funpay_component-expressions-situations-review',
    ],
)
@expression(
    FunPayOrderTrait,
    docs=ExpressionDocs(
        name='Данные FunPay заказа',
        overview=(
            'Показывает данные заказа: номер, название, сумму, количество, '
            'ник покупателя в игре и другое. '
        ),
        args_docs={
            'mode': ArgDocs(
                name='Что показать',
                key='mode',
                overview=(
                    'Какие данные заказа показать. '
                    'Если у заказа нет таких данных (например, у него нет сервера), '
                    'вместо них будет пустая строка.'
                ),
                possible_values={
                    'id': 'Номер заказа',
                    'buyer': 'Имя покупателя на FunPay',
                    'name': 'Название заказа (краткое описание товара)',
                    'total': 'Сумма заказа (без знака валюты)',
                    'amount': 'Количество купленных единиц товара (если не указано, то 1)',
                    'player': 'Ник покупателя в игре',
                    'game': 'Название игры',
                    'server': 'Название сервера',
                    'side': 'Название стороны (например, фракции)',
                },
                default='id',
            ),
        },
        usage_examples=[
            UsageExample(
                example='${expression_call_key}',
                description='Результат: «ABCD1234».\nЗависит от номера заказа.',
            ),
            UsageExample(
                example='Спасибо за заказ ${expression_call_key}(id)!',
                description=(
                    'Результат: «Спасибо за заказ ABCD1234!».\nЗависит от номера заказа.'
                ),
            ),
            UsageExample(
                example='${expression_call_key}(buyer), спасибо за заказ!',
                description=(
                    'Результат: «BestBuyer, спасибо за заказ!».\n'
                    'Зависит от имени покупателя на FunPay. '
                    'Это не ник в игре, его показывает режим player.'
                ),
            ),
            UsageExample(
                example='Вы купили: ${expression_call_key}(name)',
                description=('Результат: «Вы купили: 1000 золота».\nЗависит от названия заказа.'),
            ),
            UsageExample(
                example='Сумма заказа: ${expression_call_key}(total)',
                description=(
                    'Результат: «Сумма заказа: 150».\n'
                    'Зависит от суммы заказа. Знак валюты не добавляется, '
                    'при необходимости допишите его в тексте.'
                ),
            ),
            UsageExample(
                example='Кэшбэк: $percent(${expression_call_key}(total), 5) ₽',
                description=(
                    'Результат: «Кэшбэк: 7.5 ₽».\n'
                    'Сумма и количество возвращаются числами, '
                    'поэтому их можно передать в другое выражение. '
                    'Результат зависит от суммы заказа.'
                ),
            ),
            UsageExample(
                example=(
                    '${expression_call_key}(amount) шт. для игрока '
                    '${expression_call_key}(player) в игре ${expression_call_key}(game)'
                ),
                description=(
                    'Результат: «3 шт. для игрока Hero123 в игре Minecraft».\n'
                    'Зависит от данных заказа.'
                ),
            ),
            UsageExample(
                example='Сервер: ${expression_call_key}(server)',
                description=(
                    'Результат: «Сервер: Europe».\n'
                    'Если у заказа нет сервера, останется только «Сервер: ».'
                ),
            ),
        ],
    ),
)
async def order_info(
    traits: TraitsContainer,
    mode: Literal[
        'id',
        'buyer',
        'name',
        'total',
        'amount',
        'player',
        'game',
        'server',
        'side',
    ] = 'id',
) -> str | int | float | Decimal:
    trait = traits[FunPayOrderTrait]

    if mode == 'id':
        return trait.order_info.order_uid
    if mode == 'buyer':
        return trait.order_info.buyer.name
    if mode == 'name':
        return trait.order_info.description
    if mode == 'total':
        # Decimal is what the math expressions return: no float noise, `150.0` is `150`.
        return Decimal(str(trait.order_info.amount)).normalize() + 0
    if mode == 'amount':
        return trait.order_info.type_data.amount or 1
    if mode == 'player':
        return trait.order_info.type_data.player or ''
    if mode == 'game':
        return trait.order_info.game.name
    if mode == 'server':
        return trait.order_info.type_data.server.name if trait.order_info.type_data.server else ''
    if mode == 'side':
        return trait.order_info.type_data.side.name if trait.order_info.type_data.side else ''
    raise ValueError(
        f'Неизвестный режим: {mode!r}. '
        'Доступные режимы: id, buyer, name, total, amount, player, game, server, side.',
    )


@_mgr.register(
    call_key='goods',
    category=['app-expressions-categories-other'],
    situations=['app-funpay_component-expressions-situations-new_order'],
)
@expression(
    FunPayGoodsTrait,
    docs=ExpressionDocs(
        name='Товары автовыдачи',
        overview=(
            'Подставляет товары, которые должны быть выданы пользователю за заказ. '
            'Каждый товар выводится с новой строки. '
            'Если товаров нет, вместо них будет пустая строка.'
        ),
        usage_examples=[
            UsageExample(
                example='Ваш Steam ключ:\n${expression_call_key}',
                description=(
                    'Результат: «Ваш Steam ключ:\nKEY-1234-ABCD».\n'
                    'Зависит от товаров, выданных по заказу.'
                ),
            ),
        ],
    ),
)
class GoodsOrder(ExpressionWithRendererProto):
    def __init__(self) -> None:
        pass

    async def __call__(self, traits: TraitsContainer) -> tuple[str, ...]:
        trait = traits[FunPayGoodsTrait]
        return trait.goods

    async def render(self, _: TraitsContainer, val: tuple[str, ...]) -> str:
        return '\n'.join(val)
