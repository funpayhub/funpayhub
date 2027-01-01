from __future__ import annotations

from conclave.platform.expressions.manager import ExpressionsManager
from conclave.platform.expressions.manager.situation import SituationInfo


_mgr = ExpressionsManager({})


_mgr.situations_graph.define_situation(
    situation_id='app-funpay_component-expressions-situations-event',
    info=SituationInfo(
        name='Событие на FunPay',
        description='Выражения, которые доступны при любом событии на FunPay.',
    ),
)

_mgr.situations_graph.define_situation(
    situation_id='app-funpay_component-expressions-situations-message',
    info=SituationInfo(
        name='Сообщение на FunPay',
        description='Выражения, которые доступны при ответе на сообщение на FunPay.',
    ),
    parents=('app-funpay_component-expressions-situations-event',),
)


_mgr.situations_graph.define_situation(
    situation_id='app-funpay_component-expressions-situations-order',
    info=SituationInfo(
        name='Заказ на FunPay',
        description='Выражения, которые доступны при ответе на новые заказ / '
        'изменение статуса заказа на FunPay.',
    ),
    parents=('app-funpay_component-expressions-situations-event',),
)

_mgr.situations_graph.define_situation(
    situation_id='app-funpay_component-expressions-situations-new_order',
    info=SituationInfo(
        name='Новый заказ на FunPay',
        description='Выражения, которые доступны при ответе на новый заказ.',
    ),
    parents=('app-funpay_component-expressions-situations-order',),
)

_mgr.situations_graph.define_situation(
    situation_id='app-funpay_component-expressions-situations-review',
    info=SituationInfo(
        name='Отзыв на FunPay',
        description='Выражения, которые доступны при ответе на новый отзыв / '
        'измененный отзыв на FunPay.',
    ),
    parents=('app-funpay_component-expressions-situations-event',),
)
