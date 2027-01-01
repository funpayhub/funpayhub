from __future__ import annotations


__all__ = ['get_categories_manager']

from conclave.platform.expressions.manager import ExpressionsManager
from conclave.platform.expressions.manager.category import ExpressionsCategoryInfo


_mgr = ExpressionsManager()

_mgr.categories_tree.define_node(
    ['app-expressions-categories-profile_info'],
    info=ExpressionsCategoryInfo(
        name='Данные профиля',
        description='Выражения, которые подставляют данные профилей разных интеграций.',
    ),
)


_mgr.categories_tree.define_node(
    ['app-expressions-categories-text'],
    info=ExpressionsCategoryInfo(
        name='Работа с текстом',
        description='Выражения для изменения и форматирования текста: '
        'смена регистра, преобразование слов и подбор правильной формы слова и т.д.',
    ),
)

_mgr.categories_tree.define_node(
    ['app-expressions-categories-math'],
    info=ExpressionsCategoryInfo(
        name='Математика',
        description='Выражения для расчётов: арифметика, проценты, скидки и округление.',
    ),
)

_mgr.categories_tree.define_node(
    ['app-expressions-categories-other'],
    info=ExpressionsCategoryInfo(
        name='Разное',
        description='Выражения, которые не относятся к другим категориям: '
        'случайный выбор, приветствие, время и дата.',
    ),
)

_mgr.categories_tree.define_node(
    ['app-expressions-categories-event_info'],
    info=ExpressionsCategoryInfo(
        name='Данные событий',
        description='Выражения, которые подставляют данные о разных событиях: '
        'данные о заказе, данные об отзыве и т.д.',
    ),
)

_mgr.categories_tree.define_node(
    ['app-expressions-categories-attachments'],
    info=ExpressionsCategoryInfo(
        name='Вложения',
        description='Выражения, которые позволяют прикреплять к сообщениям медиа: '
        'изображения, аудио и пр.',
    ),
)


def get_categories_manager() -> ExpressionsManager:
    mgr = ExpressionsManager()
    mgr.merge_from(_mgr)

    return mgr
