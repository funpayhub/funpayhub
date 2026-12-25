from __future__ import annotations

from conclave.platform.expressions.manager import ExpressionsManager
from conclave.platform.expressions.manager.situation import SituationInfo


_mgr = ExpressionsManager({})


_mgr.situations_graph.define_situation(
    situation_id='app.funpay',
    info=SituationInfo(
        name='Событие на FunPay',
        description='Выражения, которые доступны при любом событии на FunPay.',
    ),
)

_mgr.situations_graph.define_situation(
    situation_id='app.funpay.message',
    info=SituationInfo(
        name='Сообщение на FunPay',
        description='Выражения, которые доступны при ответе на сообщение на FunPay.',
    ),
    parents=('app.funpay',),
)


_mgr.situations_graph.define_situation(
    situation_id='app.funpay.order',
    info=SituationInfo(
        name='Заказ на FunPay',
        description='Выражения, которые доступны при ответе на новые заказ / '
        'изменение статуса заказа на FunPay.',
    ),
    parents=('app.funpay',),
)

_mgr.situations_graph.define_situation(
    situation_id='app.funpay.new_order',
    info=SituationInfo(
        name='Новый заказ на FunPay',
        description='Выражения, которые доступны при ответе на новый заказ.',
    ),
    parents=('app.funpay.order',),
)

_mgr.situations_graph.define_situation(
    situation_id='app.funpay.review',
    info=SituationInfo(
        name='Отзыв на FunPay',
        description='Выражения, которые доступны при ответе на новый отзыв / '
        'измененный отзыв на FunPay.',
    ),
    parents=('app.funpay',),
)
