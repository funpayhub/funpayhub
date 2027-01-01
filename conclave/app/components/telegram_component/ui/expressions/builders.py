from __future__ import annotations


__all__ = [
    'SITUATION_METADATA_KEY',
    'ExpressionsListMenuContext',
    'ExpressionDocsMenuContext',
    'expressions_ui_registry',
    'open_expressions_list',
    'available_expressions',
]

import html
from typing import Annotated
from math import ceil
from collections.abc import Mapping, Sequence

from eventry.asyncio.config import FromContext

from conclave.platform.i18n import I18nString, I18nMultiString, i
from conclave.platform.telegram.ui import (
    MenuSpec,
    UIRegistry,
    MenuContext,
    MenuBuildContext,
    MenuBuildingSpec,
    KeyboardBlockSpec,
)
from conclave.platform.expressions.docs import ArgDocs, UsageExample
from conclave.platform.expressions.manager import ExpressionEnvelope, ExpressionsManager
from conclave.platform.expressions.manager.category import ExpressionsCategoryNode
from conclave.platform.expressions.manager.situation import SituationNode

from conclave.app.properties.meta_keys import ParameterNodeMetaKeys

from .guide import GUIDE_TEXT
from .menu_ids import ExpressionsMenuIDs
from ..general.widgets import text_navigation_buttons
from ..general.callbacks import OpenMenuCallback
from ..general.finalizers import StripAndNavigationFinalizer


SITUATION_METADATA_KEY = ParameterNodeMetaKeys.expression_situation
"""Metadata key of a text parameter: ID of the situation the text is used in."""

CATEGORIES_PER_PAGE = 5
EXPRESSIONS_PER_PAGE = 8
CATEGORIES_PAGE_ID = 'categories'
EXPRESSIONS_PAGE_ID = 'expressions'

CATEGORY_EMOJI = '📁'
SITUATION_EMOJI = '🕑'
SIGNATURE_EMOJI = '✏️'

expressions_ui_registry = UIRegistry()

MENU_TITLE = i('app-telegram_component-ui-expressions-menu_title', 'Выражения')
MENU_DESCRIPTION = i(
    'app-telegram_component-ui-expressions-desc',
    'Выражения позволяют автоматически подставлять нужные данные в тексты, которые '
    'отправляются пользователям, например в сообщения и ответы на заказы и отзывы',
)
SITUATIONS_HINT = i(
    'app-telegram_component-ui-expressions-situations_hint',
    'Выберите, когда используется текст, чтобы увидеть доступные в нём выражения',
)
SITUATION_LABEL = i('app-telegram_component-ui-expressions-situation_label', 'Когда')
CATEGORY_LABEL = i('app-telegram_component-ui-expressions-category_label', 'Категория')
SITUATION_NOT_FOUND = i(
    'app-telegram_component-ui-expressions-situation_not_found',
    'Этой ситуации больше нет',
)
CATEGORY_NOT_FOUND = i(
    'app-telegram_component-ui-expressions-category_not_found',
    'Этой категории больше нет',
)
NO_EXPRESSIONS = i('app-telegram_component-ui-expressions-no_expressions', 'Здесь нет выражений')
EXPRESSION_NOT_FOUND = i(
    'app-telegram_component-ui-expressions-expression_not_found',
    'Здесь это выражение недоступно',
)
EXPRESSION_TITLE = i('app-telegram_component-ui-expressions-expression_title', 'Выражение')
SIGNATURE_LABEL = i('app-telegram_component-ui-expressions-signature_label', 'Синтаксис')
GUIDE_BUTTON = i('app-telegram_component-ui-expressions-guide_btn', 'Как это работает?')
COPY_BUTTON = i('app-telegram_component-ui-expressions-copy_btn', 'Копировать')
USAGE_EXAMPLES = i('app-telegram_component-ui-expressions-usage_examples', 'Примеры')
PARAMETERS = i('app-telegram_component-ui-expressions-parameters', 'Параметры')

PARAMETER_KINDS = {
    'normal': i(
        'app-telegram_component-ui-expressions-parameter_kind-normal',
        'По порядку или по имени',
    ),
    'positional_only': i(
        'app-telegram_component-ui-expressions-parameter_kind-positional_only',
        'Только по порядку',
    ),
    'keyword_only': i(
        'app-telegram_component-ui-expressions-parameter_kind-kw_only',
        'Только по имени',
    ),
    'variadic': i(
        'app-telegram_component-ui-expressions-parameter_kind-variadic',
        'По порядку, сколько угодно',
    ),
}
PARAMS_TABLE_PROPERTY = i(
    'app-telegram_component-ui-expressions-params_table-property',
    'Свойство',
)
PARAMS_TABLE_VALUE = i('app-telegram_component-ui-expressions-params_table-value', 'Значение')
PARAMS_TABLE_NAME = i('app-telegram_component-ui-expressions-params_table-name', 'Имя')
PARAMS_TABLE_IS_REQUIRED = i(
    'app-telegram_component-ui-expressions-params_table-is_required',
    'Обязательный',
)
PARAMS_TABLE_REQUIRED = i('app-telegram_component-ui-expressions-params_table-required', 'Да')
PARAMS_TABLE_NOT_REQUIRED = i(
    'app-telegram_component-ui-expressions-params_table-not_required',
    'Нет',
)
PARAMS_TABLE_KIND = i('app-telegram_component-ui-expressions-params_table-kind', 'Как передавать')
PARAMS_TABLE_DEFAULT = i(
    'app-telegram_component-ui-expressions-params_table-default',
    'По умолчанию',
)
PARAMS_TABLE_POSSIBLE_VALUES = i(
    'app-telegram_component-ui-expressions-params_table-possible_values',
    'Возможные значения',
)
POSSIBLE_VALUES_TABLE_VALUE = i(
    'app-telegram_component-ui-expressions-possible_values_table-value',
    'Значение',
)
POSSIBLE_VALUES_TABLE_DESC = i(
    'app-telegram_component-ui-expressions-possible_values_table-desc',
    'Описание',
)


class ExpressionsListMenuContext(MenuContext):
    situation: str | None = None
    """ID of the situation to show expressions for. ``None`` is the root situation."""

    category: tuple[str, ...] = ()
    """Path of the category to show. The empty path is the top level."""


class ExpressionDocsMenuContext(MenuContext):
    situation: str | None = None
    """ID of the situation the expression is shown for. ``None`` is the root situation."""

    call_key: str


def open_expressions_list(
    situation_id: str | None = None,
    category: Sequence[str] = (),
    *,
    new_message: bool = False,
) -> OpenMenuCallback:
    """Callback data that opens the expressions available in a situation."""
    return OpenMenuCallback(
        menu_id=ExpressionsMenuIDs.expressions_list_menu,
        context=ExpressionsListMenuContext(
            situation=situation_id,
            category=tuple(category),
        ).dump(),
        new_message=new_message,
    )


def available_expressions(
    manager: ExpressionsManager,
    situation: SituationNode,
) -> dict[str, ExpressionEnvelope]:
    """Expressions available in ``situation``, by call key.

    A registration is available if any of its situations is in the linearization of
    ``situation``. If several registrations of a call key are, the one with the situation that
    comes first in it wins.
    """
    order = {node: index for index, node in enumerate(situation.linearization)}

    def position(envelope: ExpressionEnvelope) -> int:
        return min((order[i] for i in envelope.situations if i in order), default=len(order))

    result: dict[str, ExpressionEnvelope] = {}
    for call_key in sorted(manager.call_keys):
        candidates = [i for i in manager.get_registrations(call_key) if position(i) < len(order)]
        if candidates:
            result[call_key] = min(candidates, key=position)
    return result


def _resolve_situation(
    manager: ExpressionsManager,
    situation_id: str | None,
) -> SituationNode | None:
    graph = manager.situations_graph
    return graph.root if situation_id is None else graph.situations.get(situation_id)


def _find_category(
    root: ExpressionsCategoryNode,
    path: Sequence[str],
) -> ExpressionsCategoryNode | None:
    node = root
    for category_id in path:
        child = node.children.get(category_id)
        if child is None:
            return None
        node = child
    return node


def _category_name(category: ExpressionsCategoryNode) -> str:
    return category.info.name if category.defined else category.id


def _category_path(envelope: ExpressionEnvelope) -> tuple[str, ...]:
    return envelope.category.path if envelope.category is not None else ()


def _fill_call_key(text: str, call_key: str) -> str:
    """Fills ``{expression_call_key}`` in a docs text.

    In translations it is available as ``{ $expression_call_key }``.
    """
    if isinstance(text, I18nString):
        return i(text.key, text.fallback, {**text.kwargs, 'expression_call_key': call_key})
    return text.replace('{expression_call_key}', call_key)


def _situation_block(situation: SituationNode, *, description: bool = True) -> I18nMultiString:
    block = I18nMultiString(
        f'<p>{SITUATION_EMOJI} <b>',
        SITUATION_LABEL,
        ':</b> ',
        situation.info.name,
        '</p>',
    )
    if description and situation.info.description:
        block += I18nMultiString('<p><i>', situation.info.description, '</i></p>')
    return block


def _category_block(category: ExpressionsCategoryNode) -> I18nMultiString:
    chain = reversed([i for i in category.chain_to_root if not i.can_be_attached])
    block = I18nMultiString(
        f'<p>{CATEGORY_EMOJI} <b>',
        CATEGORY_LABEL,
        ':</b> ',
        I18nMultiString(*(_category_name(i) for i in chain), separator=' › '),
        '</p>',
    )
    if category.defined and category.info.description:
        block += I18nMultiString('<p><i>', category.info.description, '</i></p>')
    return block


def _guide_button() -> KeyboardBlockSpec:
    return KeyboardBlockSpec.callback_button(
        block_id='app-telegram_component-ui-expressions-open_guide',
        text=GUIDE_BUTTON,
        callback_data=OpenMenuCallback(
            menu_id=ExpressionsMenuIDs.guide_menu,
            context=MenuContext().dump(),
        ),
    )


def _page(items: Sequence[KeyboardBlockSpec], page: int, per_page: int) -> tuple[int, int]:
    """Clamped current page and number of pages."""
    pages = max(1, ceil(len(items) / per_page))
    return min(max(page, 0), pages - 1), pages


@expressions_ui_registry.add_menu_builder(
    menu_id=ExpressionsMenuIDs.situations_list_menu,
    context_type=MenuContext,
)
async def build_situations_list_menu(
    ctx: MenuBuildContext[MenuContext],
    expr: Annotated[ExpressionsManager, FromContext('expressions_manager')],
) -> MenuBuildingSpec:
    menu_spec = MenuSpec(
        header_text=I18nMultiString('<h2>', MENU_TITLE, '</h2>'),
        body_text=I18nMultiString(
            '<p>',
            MENU_DESCRIPTION,
            '</p><p><i>',
            SITUATIONS_HINT,
            '</i></p>',
        ),
    )

    for situation_id, situation in expr.situations_graph.situations.items():
        amount = len(available_expressions(expr, situation))
        menu_spec.main_keyboard.append(
            KeyboardBlockSpec.callback_button(
                block_id=f'app-telegram_component-ui-expressions-open_situation-{situation_id}',
                text=I18nMultiString(f'{SITUATION_EMOJI} ', situation.info.name, f' ({amount})'),
                callback_data=open_expressions_list(situation_id),
            ),
        )

    menu_spec.footer_keyboard.append(_guide_button())
    return MenuBuildingSpec(menu=menu_spec, finalizer=StripAndNavigationFinalizer())


@expressions_ui_registry.add_menu_builder(
    menu_id=ExpressionsMenuIDs.expressions_list_menu,
    context_type=ExpressionsListMenuContext,
)
async def build_expressions_list_menu(
    ctx: MenuBuildContext[ExpressionsListMenuContext],
    expr: Annotated[ExpressionsManager, FromContext('expressions_manager')],
) -> MenuBuildingSpec:
    menu_spec = MenuSpec(header_text=I18nMultiString('<h2>', MENU_TITLE, '</h2>'))
    finalizer = StripAndNavigationFinalizer()

    situation = _resolve_situation(expr, ctx.context.situation)
    category = _find_category(expr.categories_tree, ctx.context.category)
    if situation is None or category is None:
        error = SITUATION_NOT_FOUND if situation is None else CATEGORY_NOT_FOUND
        menu_spec.body_text = I18nMultiString('<p>', error, '</p>')
        return MenuBuildingSpec(menu=menu_spec, finalizer=finalizer)

    path = category.path
    menu_spec.header_text += _situation_block(situation)
    if path:
        menu_spec.header_text += _category_block(category)

    available = available_expressions(expr, situation).values()

    # Subcategories with at least one available expression in them or below them.
    category_buttons: list[KeyboardBlockSpec] = []
    for subcategory in category.children.values():
        sub_path = subcategory.path
        amount = sum(1 for i in available if _category_path(i)[: len(sub_path)] == sub_path)
        if not amount:
            continue
        category_buttons.append(
            KeyboardBlockSpec.callback_button(
                block_id=f'app-telegram_component-ui-expressions-open_category-{"-".join(sub_path)}',
                text=I18nMultiString(
                    f'{CATEGORY_EMOJI} ',
                    _category_name(subcategory),
                    f' ({amount})',
                ),
                callback_data=open_expressions_list(ctx.context.situation, sub_path),
            ),
        )

    expression_buttons = [
        KeyboardBlockSpec.callback_button(
            block_id=f'app-telegram_component-ui-expressions-open_expression-{envelope.call_key}',
            text=I18nMultiString(envelope.expression.docs.name, f' (${envelope.call_key})'),
            callback_data=OpenMenuCallback(
                menu_id=ExpressionsMenuIDs.expression_docs_menu,
                context=ExpressionDocsMenuContext(
                    situation=ctx.context.situation,
                    call_key=envelope.call_key,
                ).dump(),
            ),
        )
        for envelope in available
        if _category_path(envelope) == path
    ]

    text_pages = ctx.view_state.text_page

    page, pages = _page(
        category_buttons,
        text_pages.get(CATEGORIES_PAGE_ID, 0),
        CATEGORIES_PER_PAGE,
    )
    start = page * CATEGORIES_PER_PAGE
    menu_spec.header_keyboard.extend(category_buttons[start : start + CATEGORIES_PER_PAGE])
    if navigation := text_navigation_buttons(CATEGORIES_PAGE_ID, pages, page):
        menu_spec.header_keyboard.append(
            KeyboardBlockSpec.prerendered_block('categories_navigation', block=navigation),
        )

    page, pages = _page(
        expression_buttons,
        text_pages.get(EXPRESSIONS_PAGE_ID, 0),
        EXPRESSIONS_PER_PAGE,
    )
    start = page * EXPRESSIONS_PER_PAGE
    menu_spec.main_keyboard.extend(expression_buttons[start : start + EXPRESSIONS_PER_PAGE])
    if navigation := text_navigation_buttons(EXPRESSIONS_PAGE_ID, pages, page):
        menu_spec.footer_keyboard.append(
            KeyboardBlockSpec.prerendered_block('expressions_navigation', block=navigation),
        )

    if not category_buttons and not expression_buttons:
        menu_spec.body_text = I18nMultiString('<p>', NO_EXPRESSIONS, '</p>')

    menu_spec.footer_keyboard.append(_guide_button())
    return MenuBuildingSpec(menu=menu_spec, finalizer=finalizer)


@expressions_ui_registry.add_menu_builder(
    menu_id=ExpressionsMenuIDs.guide_menu,
    context_type=MenuContext,
)
async def build_guide_menu(ctx: MenuBuildContext[MenuContext]) -> MenuBuildingSpec:
    return MenuBuildingSpec(
        menu=MenuSpec(body_text=GUIDE_TEXT),
        finalizer=StripAndNavigationFinalizer(),
    )


@expressions_ui_registry.add_menu_builder(
    menu_id=ExpressionsMenuIDs.expression_docs_menu,
    context_type=ExpressionDocsMenuContext,
)
class ExpressionDocsMenuBuilder:
    async def __call__(
        self,
        ctx: MenuBuildContext[ExpressionDocsMenuContext],
        expr: Annotated[ExpressionsManager, FromContext('expressions_manager')],
    ) -> MenuBuildingSpec:
        call_key = ctx.context.call_key
        menu_spec = MenuSpec(
            header_text=I18nMultiString(
                '<h2>',
                EXPRESSION_TITLE,
                f' <code>${call_key}</code></h2>',
            ),
        )
        finalizer = StripAndNavigationFinalizer()

        situation = _resolve_situation(expr, ctx.context.situation)
        if situation is None:
            menu_spec.body_text = I18nMultiString('<p>', SITUATION_NOT_FOUND, '</p>')
            return MenuBuildingSpec(menu=menu_spec, finalizer=finalizer)

        envelope = available_expressions(expr, situation).get(call_key)
        if envelope is None:
            menu_spec.body_text = I18nMultiString('<p>', EXPRESSION_NOT_FOUND, '</p>')
            return MenuBuildingSpec(menu=menu_spec, finalizer=finalizer)

        docs = envelope.expression.docs
        signature = html.escape(_fill_call_key(docs.signature, call_key), quote=False)
        menu_spec.header_text += I18nMultiString(
            f'<p>{SIGNATURE_EMOJI} <b>',
            SIGNATURE_LABEL,
            f':</b> <code>{signature}</code></p>',
        )
        menu_spec.header_text += _situation_block(situation, description=False)

        menu_spec.body_text = I18nMultiString(
            '<blockquote>',
            _fill_call_key(docs.overview, call_key),
            '</blockquote>',
        )
        if docs.usage_examples:
            menu_spec.body_text += I18nMultiString('<hr /><h3>', USAGE_EXAMPLES, '</h3>')
            menu_spec.body_text += I18nMultiString(
                *(self.build_usage_example(i, call_key) for i in docs.usage_examples),
                separator='<hr />',
            )
        if docs.args_docs:
            menu_spec.body_text += I18nMultiString('<hr /><h3>', PARAMETERS, '</h3>')
            for arg in docs.args_docs.values():
                menu_spec.body_text += self.build_arg_doc(arg)

        menu_spec.footer_keyboard.append(
            KeyboardBlockSpec.copy_text_button(
                block_id='app-telegram_component-ui-expressions-copy_call',
                text=I18nMultiString(COPY_BUTTON, f' ${call_key}'),
                copy_text=f'${call_key}',
                style='success',
            ),
        )
        return MenuBuildingSpec(menu=menu_spec, finalizer=finalizer)

    def build_usage_example(self, example: UsageExample, call_key: str) -> I18nMultiString:
        return I18nMultiString(
            '<p><code>',
            _fill_call_key(example.example, call_key),
            '</code></p><p><i>',
            _fill_call_key(example.description, call_key),
            '</i></p>',
        )

    def build_arg_doc(self, arg_doc: ArgDocs) -> I18nMultiString:
        rows = [
            (PARAMS_TABLE_NAME, f'<code>{arg_doc.key}</code>'),
            (
                PARAMS_TABLE_IS_REQUIRED,
                PARAMS_TABLE_REQUIRED if arg_doc.required else PARAMS_TABLE_NOT_REQUIRED,
            ),
            (PARAMS_TABLE_KIND, PARAMETER_KINDS.get(arg_doc.kind, arg_doc.kind)),
        ]
        if isinstance(arg_doc.possible_values, str):
            rows.append((PARAMS_TABLE_POSSIBLE_VALUES, arg_doc.possible_values))
        if arg_doc.default is not None:
            rows.append((PARAMS_TABLE_DEFAULT, f'<code>{arg_doc.default}</code>'))

        result = I18nMultiString(
            '<details><summary>',
            arg_doc.name,
            f' (<code>{arg_doc.key}</code>)</summary><i>',
            arg_doc.overview,
            '</i>\n<table bordered striped><tr><th align="center">',
            PARAMS_TABLE_PROPERTY,
            '</th><th align="center">',
            PARAMS_TABLE_VALUE,
            '</th></tr>',
        )
        for label, value in rows:
            result += I18nMultiString('<tr><td>', label, '</td><td>', value, '</td></tr>')
        result += '</table>'

        if isinstance(arg_doc.possible_values, Mapping):
            result += I18nMultiString(
                '<hr /><h4>',
                PARAMS_TABLE_POSSIBLE_VALUES,
                '</h4><table bordered striped><tr><th align="center">',
                POSSIBLE_VALUES_TABLE_VALUE,
                '</th><th align="center">',
                POSSIBLE_VALUES_TABLE_DESC,
                '</th></tr>',
            )
            for key, desc in arg_doc.possible_values.items():
                result += I18nMultiString(
                    f'<tr><td><code>{key}</code></td><td>',
                    desc,
                    '</td></tr>',
                )
            result += '</table>'

        return result + '</details>'
