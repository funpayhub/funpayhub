"""Example situations: when a text is used.

A situation sees its own expressions and the expressions of its ancestors, closest first:

    Всегда
    └── Новое сообщение
        └── Новый заказ
            └── Заказ выполнен

So a text sent when an order is completed can use order, message, user and general
expressions, while a text sent for a new message can't use order expressions.
"""

from __future__ import annotations


__all__ = ['Situations', 'define_example_situations']

from hubplatform.expressions.manager import ExpressionsManager
from hubplatform.expressions.manager.situation import SituationInfo


class Situations:
    ALWAYS = 'hubplatform.always'
    NEW_MESSAGE = 'examples.new_message'
    NEW_ORDER = 'examples.new_order'
    ORDER_COMPLETED = 'examples.order_completed'


def define_example_situations(manager: ExpressionsManager) -> None:
    graph = manager.situations_graph
    graph.define_situation(
        Situations.NEW_MESSAGE,
        SituationInfo(
            name='Новое сообщение',
            description='Текст отправляется в ответ на сообщение пользователя',
        ),
    )
    graph.define_situation(
        Situations.NEW_ORDER,
        SituationInfo(
            name='Новый заказ',
            description='Текст отправляется покупателю, когда он оплатил заказ',
        ),
        parents=(Situations.NEW_MESSAGE,),
    )
    graph.define_situation(
        Situations.ORDER_COMPLETED,
        SituationInfo(
            name='Заказ выполнен',
            description='Текст отправляется покупателю, когда он подтвердил выполнение заказа',
        ),
        parents=(Situations.NEW_ORDER,),
    )
