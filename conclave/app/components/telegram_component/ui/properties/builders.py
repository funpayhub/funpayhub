from __future__ import annotations

from typing import Any, TypeVar
from html import escape
from functools import partial
from collections.abc import Mapping, Callable, Awaitable

from pydantic import Field
from pyconfigtree import (
    Node,
    Properties,
    IntParameter,
    BoolParameter,
    ListParameter,
    FloatParameter,
    StringParameter,
)
from eventry.asyncio.callable_wrappers import CallableWrapper

from conclave.platform.i18n.base import Translator
from conclave.platform.i18n.types import i
from conclave.platform.telegram.ui import (
    Button,
    Keyboard,
    MenuSpec,
    UIRegistry,
    MenuContext,
    MenuBuildContext,
    MenuBuildingSpec,
    KeyboardBlockSpec,
)
from conclave.platform.logging.loggers import telegram as telegram_logger

from conclave.app.properties.meta_keys import ParameterNodeMetaKeys, PropertiesNodeMetaKeys

from . import callbacks as cbs
from ..general import callbacks as ui_cbs
from .menu_ids import PropertiesMenuIDs
from ..general.widgets import cancel_button, confirmable_button
from ..general.finalizers import StripAndNavigationFinalizer
from ..expressions.builders import open_expressions_list


logger = telegram_logger.ui
properties_ui_registry = UIRegistry()

EXPRESSIONS_BUTTON = i('app-telegram_component-ui-properties-expressions_btn', '♾️ Выражения')


def _add_expressions_button(menu_spec: MenuSpec, node: Node) -> None:
    """Adds a button that opens, in a new message, the expressions available in the situation
    the node's text is used in, if the node names one in its metadata
    (``ParameterNodeMetaKeys.expression_situation``).
    """
    situation_id = node.metadata.get(ParameterNodeMetaKeys.expression_situation)
    if not isinstance(situation_id, str):
        return
    menu_spec.footer_keyboard.append(
        KeyboardBlockSpec.callback_button(
            block_id='app-telegram_component-ui-properties-open_expressions',
            text=EXPRESSIONS_BUTTON,
            callback_data=open_expressions_list(situation_id, new_message=True),
        ),
    )


BUTTON_BUILDERS: dict[type[Node], CallableWrapper[KeyboardBlockSpec]] = {}

_N = TypeVar('_N', bound=Node, default=Any, contravariant=True)
ButtonBuilderType = Callable[[_N, Translator], Awaitable[KeyboardBlockSpec]]


def _get_node_builder(node: Node) -> CallableWrapper[KeyboardBlockSpec] | None:
    for node_type in reversed(list(BUTTON_BUILDERS.keys())):
        if isinstance(node, node_type):
            return BUTTON_BUILDERS[node_type]
    return None


def register_node_button_builder[T: ButtonBuilderType](for_type: type[Node]) -> Callable[[T], T]:
    def inner(builder: T) -> T:
        BUTTON_BUILDERS[for_type] = CallableWrapper(builder)
        return builder

    return inner


class NodeMenuContext(MenuContext):
    node_path: list[str]


class ListNodeMenuContext(NodeMenuContext):
    editing: bool = False
    selected_indexes: set[int] = Field(default_factory=set)


class ManualValueInputContext(NodeMenuContext):
    open_session_id: str


@properties_ui_registry.add_menu_builder(
    menu_id=PropertiesMenuIDs.properties_menu,
    context_type=NodeMenuContext,
)
async def properties_menu_builder(
    ctx: MenuBuildContext[NodeMenuContext],
    properties: Properties,
    tr: Translator,
    app_context: Mapping[str, Any],
) -> MenuBuildingSpec:
    node = properties.get_properties(path=ctx.context.node_path)
    menu_spec = MenuSpec()
    for subnode in node.subnodes.values():
        if (builder := _get_node_builder(subnode)) is None:
            menu_spec.main_keyboard.append(
                KeyboardBlockSpec.callback_button(
                    block_id='app-telegram_component-ui-properties-unknown_node',
                    text=tr.translate('app-telegram_component-ui-properties-unknown_node_type'),
                    callback_data=ui_cbs.DummyCallback(),
                ),
            )
            continue
        menu_spec.main_keyboard.append(await builder(args=[subnode, tr], data=app_context))
    name = tr.translate(node.name or 'app-telegram_component-ui-properties-default_name')
    menu_spec.header_text = f'<h2>{escape(name)}</h2>'
    body_text = f'<i>{escape(tr.translate(node.description))}</i>' if node.description else ''

    show_preview: list[list[str]] = node.metadata.get(
        PropertiesNodeMetaKeys.frontend_show_subnode_values,
        [],
    )

    try:
        nodes = []
        for node_path in show_preview:
            try:
                nodes.append(node.get_parameter(node_path))
            except Exception:
                logger.warning(
                    'Unable to build a preview for node %s of node %s.',
                    node_path,
                    node.path,
                    exc_info=True,
                )
                continue

        nodes.sort(key=lambda k: not isinstance(k, (IntParameter, FloatParameter, BoolParameter)))

        text = ''

        for param in nodes:
            if isinstance(param, (ListParameter, Properties)):
                continue

            if isinstance(param, (IntParameter, FloatParameter, BoolParameter)):
                text += (
                    f'<p><b><i>{_get_emoji_from_node(param)}{escape(param.name)}: </i></b>'
                    f'<code>{param.value}</code></p>'
                )
            else:
                if isinstance(param, StringParameter) and not param.value:
                    continue
                text += (
                    f'<br><p><b><i>{_get_emoji_from_node(param)}{escape(param.name)}: </i></b></p>'
                    f'<blockquote>{escape(param.value)[:500]}</blockquote>'
                )
        if text:
            body_text += f'{"<br>" if body_text else ""}{text}'

    except:
        logger.error(
            'An error occurred while building parameter previews for node %s.',
            node.path,
            exc_info=True,
        )

    menu_spec.body_text = body_text

    if node.metadata.get(PropertiesNodeMetaKeys.frontend_allow_deletion):
        menu_spec.footer_keyboard.append(
            KeyboardBlockSpec.prerendered_block(
                block_id='app-telegram_component-ui-properties-remove_node',
                block=confirmable_button(
                    id='app-telegram_component-ui-properties-remove_node',
                    ctx=ctx.context,
                    text='Удалить',
                    style='danger',
                    cancel_buttons=3,
                    randomize_confirm_button_pos=True,
                    callback_data=cbs.RemoveNodeCallback(node_path=list(node.path)),
                ),
            ),
        )

    return MenuBuildingSpec(menu=menu_spec, finalizer=StripAndNavigationFinalizer())


@properties_ui_registry.add_menu_builder(
    menu_id=PropertiesMenuIDs.list_param_menu,
    context_type=ListNodeMenuContext,
)
class ListParamMenuBuilder:
    async def __call__(
        self,
        ctx: MenuBuildContext[ListNodeMenuContext],
        properties: Properties,
        translator: Translator,
        app_context: Mapping[str, Any],
    ) -> MenuBuildingSpec:
        node = properties.get_parameter(ctx.context.node_path)
        menu_spec = MenuSpec()
        if not isinstance(node, ListParameter):
            raise TypeError(
                i(
                    'app-telegram_component-ui-properties-list_param-err-not_a_list_param',
                    'Cannot build list param menu for not a ListParameter.',
                    {},
                ),
            )
        for index, val in enumerate(node.value):
            if ctx.context.editing:
                menu_spec.main_keyboard.append(
                    KeyboardBlockSpec(
                        block_id=f'app-telegram_component-ui-properties-list_param-select_item-{index}',
                        builder=partial(self.item_btn, index, val, ctx),
                    ),
                )
            else:
                menu_spec.main_keyboard.append(
                    KeyboardBlockSpec.copy_text_button(
                        block_id=f'app-telegram_component-ui-properties-list_param-item-{index}',
                        text=str(val),
                        copy_text=str(val),
                    ),
                )

        menu_spec.footer_keyboard.append(
            KeyboardBlockSpec(
                block_id='app-telegram_component-ui-properties-list_param-edit_panel',
                builder=partial(self.edit_panel, ctx=ctx, translator=translator),
            ),
        )

        if ctx.context.selected_indexes and ctx.context.editing:
            menu_spec.footer_keyboard.append(
                KeyboardBlockSpec(
                    block_id='app-telegram_component-ui-properties-list_param-control',
                    builder=partial(self.control_panel, ctx=ctx.context, translator=translator),
                ),
            )

        menu_spec.header_text = f'<h2>{escape(translator.translate(node.name))}</h2>'
        menu_spec.body_text = f'<i>{escape(translator.translate(node.description))}</i>'
        return MenuBuildingSpec(menu=menu_spec, finalizer=StripAndNavigationFinalizer())

    async def edit_panel(
        self,
        ctx: MenuBuildContext[ListNodeMenuContext],
        translator: Translator,
    ) -> Keyboard:
        edit_text = (
            'app-telegram_component-ui-properties-list_param-enter_edit_mode_btn'
            if not ctx.context.editing
            else 'app-telegram_component-ui-properties-list_param-exit_edit_mode_btn'
        )
        edit_button = Button(
            button_id='app-telegram_component-ui-properties-list_param-toggle_editing_mode',
            text=translator.translate(edit_text),
            callback_data=ui_cbs.OpenMenuCallback(
                menu_id=PropertiesMenuIDs.list_param_menu,
                context=ctx.context.model_copy(update={'editing': not ctx.context.editing}).dump(),
                move_to_history=False,
                keyboard_page=ctx.view_state.keyboard_page,
                text_page=ctx.view_state.text_page,
            ),
            style='danger' if ctx.context.editing else None,
        )

        if not ctx.context.editing:
            add_button = Button(
                button_id='app-telegram_component-ui-properties-list_param-add',
                text=translator.translate(
                    'app-telegram_component-ui-properties-list_param-add_item',
                ),
                callback_data=cbs.InsertItemsInListCallback(node_path=ctx.context.node_path),
            )
            return [[edit_button, add_button]]

        if len(ctx.context.selected_indexes) == 1:
            selected = next(iter(ctx.context.selected_indexes))
            up_button = Button(
                button_id='app-telegram_component-ui-properties-list_param-insert_items_upper',
                text=translator.translate(
                    'app-telegram_component-ui-properties-list_param-insert_above',
                ),
                callback_data=cbs.InsertItemsInListCallback(
                    node_path=ctx.context.node_path,
                    index=selected,
                    before=True,
                ),
            )
            down_button = Button(
                button_id='app-telegram_component-ui-properties-list_param-insert_items_down',
                text=translator.translate(
                    'app-telegram_component-ui-properties-list_param-insert_below',
                ),
                callback_data=cbs.InsertItemsInListCallback(
                    node_path=ctx.context.node_path,
                    index=selected,
                ),
            )
            return [[edit_button, up_button, down_button]]

        return [[edit_button]]

    async def item_btn(
        self,
        index: int,
        val: Any,
        ctx: MenuBuildContext[ListNodeMenuContext],
    ) -> Keyboard:
        indexes = ctx.context.selected_indexes
        selected = index in indexes
        new_indexes = indexes | {index} if not selected else indexes - {index}

        button = Button(
            button_id='app-telegram_component-ui-properties-list_param-select_item',
            text=str(val),
            callback_data=ui_cbs.OpenMenuCallback(
                menu_id=PropertiesMenuIDs.list_param_menu,
                context=ctx.context.model_copy(update={'selected_indexes': new_indexes}).dump(),
                move_to_history=False,
                keyboard_page=ctx.view_state.keyboard_page,
                text_page=ctx.view_state.text_page,
            ),
            style='success' if selected else None,
        )
        return [[button]]

    async def control_panel(self, ctx: ListNodeMenuContext, translator: Translator) -> Keyboard:
        buttons = []
        cancel_ctx = ctx.model_copy(update={'selected_indexes': set()})
        buttons.append(
            Button(
                button_id='app-telegram_component-ui-properties-list_param-control-move_up',
                text=translator.translate(
                    'app-telegram_component-ui-properties-list_param-move_up',
                ),
                callback_data=cbs.ListActionCallback(
                    node_path=ctx.node_path,
                    action='move_up',
                    selected=ctx.selected_indexes,
                ),
            ),
        )
        buttons.append(
            Button(
                button_id='app-telegram_component-ui-properties-list_param-control-move_down',
                text=translator.translate(
                    'app-telegram_component-ui-properties-list_param-move_down',
                ),
                callback_data=cbs.ListActionCallback(
                    node_path=ctx.node_path,
                    action='move_down',
                    selected=ctx.selected_indexes,
                ),
            ),
        )
        buttons.append(
            Button(
                button_id='app-telegram_component-ui-properties-list_param-control-remove',
                text=translator.translate(
                    'app-telegram_component-ui-properties-list_param-delete',
                ),
                callback_data=cbs.ListActionCallback(
                    node_path=ctx.node_path,
                    action='remove',
                    selected=ctx.selected_indexes,
                ),
            ),
        )
        buttons.append(
            Button(
                button_id='app-telegram_component-ui-properties-list_param-control-cancel_selection',
                text=translator.translate(
                    'app-telegram_component-ui-properties-list_param-cancel_selection',
                ),
                callback_data=ui_cbs.OpenMenuCallback(
                    menu_id=PropertiesMenuIDs.list_param_menu,
                    context=cancel_ctx.dump(),
                    move_to_history=False,
                ),
            ),
        )
        return [buttons]


@properties_ui_registry.add_menu_builder(
    menu_id=PropertiesMenuIDs.value_manual_input_menu,
    context_type=ManualValueInputContext,
)
async def build_value_manual_input_menu(
    ctx: MenuBuildContext[ManualValueInputContext],
    properties: Properties,
    translator: Translator,
) -> MenuBuildingSpec:
    menu_spec = MenuSpec()
    node = properties.get_parameter(ctx.context.node_path)
    menu_spec.header_text = f"""
<h2>
    {translator.translate('app-telegram_component-ui-properties-editing_param')} 
    {escape(translator.translate(node.name))}
</h2>"""

    body_text = f"""<i>{escape(translator.translate(node.description))}</i>
<br /><br />
<b><i>Текущее значение:</i></b>
"""
    if isinstance(node, (IntParameter, FloatParameter)):
        body_text += f' <code>{node.value}</code>'
    else:
        body_text += (
            f'<blockquote>'
            f'{escape(str(node.value)[:1000])}{"..." if len(str(node.value)) > 1000 else ""}'
            f'</blockquote>'
        )

    menu_spec.body_text = body_text
    menu_spec.footer_text = translator.translate(
        'app-telegram_component-ui-properties-enter_new_param_value',
    )
    _add_expressions_button(menu_spec, node)
    menu_spec.footer_keyboard.append(
        KeyboardBlockSpec.prerendered_block(
            block_id='app-telegram_component-ui-properties-cancel',
            block=cancel_button(open_session_id=ctx.context.open_session_id),
        ),
    )

    return MenuBuildingSpec(menu=menu_spec, finalizer=StripAndNavigationFinalizer())


@properties_ui_registry.add_menu_builder(
    menu_id=PropertiesMenuIDs.list_new_items_input_menu,
    context_type=ManualValueInputContext,
)
async def build_list_input_menu(
    ctx: MenuBuildContext[ManualValueInputContext],
    properties: Properties,
    translator: Translator,
) -> MenuBuildingSpec:
    menu_spec = MenuSpec()
    node = properties.get_parameter(ctx.context.node_path)
    menu_spec.header_text = f"""
<h2>
    {translator.translate('app-telegram_component-ui-properties-editing_param')} 
    {escape(translator.translate(node.name))}
</h2>"""
    menu_spec.body_text = f'{escape(translator.translate(node.description))}'
    menu_spec.footer_text = translator.translate(
        'app-telegram_component-ui-properties-list_param-enter_new_items',
    )

    _add_expressions_button(menu_spec, node)
    menu_spec.footer_keyboard.append(
        KeyboardBlockSpec.prerendered_block(
            block_id='app-telegram_component-ui-properties-cancel',
            block=cancel_button(open_session_id=ctx.context.open_session_id),
        ),
    )

    return MenuBuildingSpec(menu=menu_spec, finalizer=StripAndNavigationFinalizer())


def _get_emoji_from_node(node: Node) -> str:
    emoji = node.metadata.get('app-properties-telegram_ui_emoji')
    if emoji is None:
        emoji = node.metadata.get('telegram_ui_emoji')
    if emoji is None:
        emoji = node.metadata.get('emoji')
    if emoji is None:
        return ''
    return str(emoji) + ' '


@register_node_button_builder(Properties)
async def props_btn_builder(node: Properties, i18n: Translator) -> KeyboardBlockSpec:
    return KeyboardBlockSpec.callback_button(
        block_id=f'app-telegram_component-ui-properties-{"-".join(node.path)}',
        text=_get_emoji_from_node(node) + i18n.translate(node.name),
        callback_data=ui_cbs.OpenMenuCallback(
            menu_id=PropertiesMenuIDs.properties_menu,
            context=NodeMenuContext(node_path=list(node.path)).dump(),
        ),
    )


@register_node_button_builder(BoolParameter)
async def bool_param_btn_builder(node: BoolParameter, i18n: Translator) -> KeyboardBlockSpec:
    return KeyboardBlockSpec.callback_button(
        block_id=f'app-telegram_component-ui-properties-{"-".join(node.path)}',
        text=_get_emoji_from_node(node) + i18n.translate(node.name),
        callback_data=cbs.NextValueCallback(node_path=list(node.path)),
        style='danger' if not node.value else 'success',
    )


@register_node_button_builder(IntParameter)
@register_node_button_builder(FloatParameter)
@register_node_button_builder(StringParameter)
async def manual_input_btn_builder(
    node: IntParameter | FloatParameter | StringParameter,
    i18n: Translator,
) -> KeyboardBlockSpec:
    text = _get_emoji_from_node(node) + i18n.translate(node.name)

    if isinstance(node, (IntParameter, FloatParameter)):
        text += f' 【{node.value}】'

    return KeyboardBlockSpec.callback_button(
        block_id=f'app-telegram_component-ui-properties-{"-".join(node.path)}',
        text=text,
        callback_data=cbs.ManualValueInputCallback(node_path=list(node.path)),
    )


@register_node_button_builder(ListParameter)
async def list_param_btn_builder(node: ListParameter[Any], i18n: Translator) -> KeyboardBlockSpec:
    return KeyboardBlockSpec.callback_button(
        block_id=f'app-telegram_component-ui-properties-{"-".join(node.path)}',
        text=_get_emoji_from_node(node) + i18n.translate(node.name),
        callback_data=ui_cbs.OpenMenuCallback(
            menu_id=PropertiesMenuIDs.list_param_menu,
            context=NodeMenuContext(node_path=list(node.path)).dump(),
        ),
    )
