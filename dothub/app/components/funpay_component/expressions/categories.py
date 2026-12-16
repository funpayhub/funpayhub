from __future__ import annotations

from hubplatform.expressions.manager import ExpressionsManager
from hubplatform.expressions.manager.category import ExpressionsCategoryInfo


_mgr = ExpressionsManager({})


_mgr.categories_tree.define_node(
    ['attachments'],
    info=ExpressionsCategoryInfo(
        name='Вложения',
        description='Вложения',
    ),
)

_mgr.categories_tree.define_node(
    ['app.funpay'],
    info=ExpressionsCategoryInfo(
        name='FunPay',
        description='Выражения с данными FunPay.',
    ),
)
