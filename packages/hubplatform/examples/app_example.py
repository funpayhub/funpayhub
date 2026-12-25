from __future__ import annotations

import os
import sys
import asyncio
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from pyconfigtree import Properties, IntParameter, FloatParameter, StringParameter
from aiogram.types import Message

from hubplatform.plugin.repository import PypiPluginRepository
from trait_examples import register_example_trait_providers
from aiogram.filters import Command
from hubplatform.app import HubPlatformApp
from hubplatform.i18n import global_translator
from situation_examples import Situations, define_example_situations
from hubplatform.app.app import AppState
from expressions_examples import define_example_categories, register_example_expressions
from hubplatform.telegram.ui import UIManager, MenuContext
from hubplatform.logging.setup import setup_logging
from hubplatform.app.properties_meta import PropertiesNodeMetaKeys
from hubplatform.expressions.manager import ExpressionsManager
from hubplatform.app.components.telegram import TelegramComponent
from hubplatform.app.components.telegram.menu_ids import MenuIDs
from hubplatform.app.components.telegram.properties.builders import NodeMenuContext
from hubplatform.app.components.telegram.expressions.builders import SITUATION_METADATA_KEY


expressions = ExpressionsManager({})
register_example_trait_providers(expressions)
define_example_situations(expressions)
define_example_categories(expressions)
register_example_expressions(expressions)


props = Properties(node_id='root')
props.metadata[PropertiesNodeMetaKeys.frontend_show_subnode_values] = [
    ['reply_text'],
    ['order_text'],
    ['completed_text'],
    ['float_param'],
    ['int_param'],
]

# Texts with expressions. Their input menus get a button with the expressions of the situation.
for node_id, name, situation in [
    ('reply_text', 'Ответ на сообщение', Situations.NEW_MESSAGE),
    ('order_text', 'Текст после оплаты заказа', Situations.NEW_ORDER),
    ('completed_text', 'Текст после выполнения заказа', Situations.ORDER_COMPLETED),
    ('status_text', 'Статус', Situations.ALWAYS),
]:
    props.attach_node(
        StringParameter(
            node_id=node_id,
            name=name,
            description='Можно использовать выражения',
            default_value='',
            metadata={SITUATION_METADATA_KEY: situation},
        )
    )


props.attach_node(
    FloatParameter(
        node_id='float_param',
        name='Float parameter',
        description='Float parameter description',
        default_value=1.0,
    )
)


props.attach_node(
    IntParameter(
        node_id='int_param',
        name='Int parameter',
        description='Int parameter description',
        default_value=1,
    )
)


props.attach_node(
    Properties(
        node_id='removable_node',
        name='Removable node',
        description='Removable node',
        metadata={PropertiesNodeMetaKeys.frontend_allow_deletion: True},
    )
)


telegram_component = TelegramComponent(token=os.environ['HUBPLATFORM_TELEGRAM_TOKEN'])

app = HubPlatformApp(
    version='1.0.0',
    properties=props,
    expressions_manager=expressions,
    translator=global_translator(),
    components=[telegram_component],
    plugins_trusted_keys=[
        Ed25519PublicKey.from_public_bytes(Path(__file__).with_name('trusted_key').read_bytes())
    ]
)
app.plugin_manager.repositories_manager.add_repository('official', PypiPluginRepository('Официальный репозиторий', 'https://conclave.help/'))
setup_logging(translator=app.translator)


# Add some commands to telegram component
@telegram_component.dispatcher.message(Command('props'))
async def send_props_menu(message: Message, ui_manager: UIManager) -> None:
    await ui_manager.open_menu(
        menu_id=MenuIDs.properties.properties_menu,
        context=NodeMenuContext(node_path=[]),
        environment=message,
    )


@telegram_component.dispatcher.message(Command('sources'))
async def send_sources_list_menu(message: Message, ui_manager: UIManager) -> None:
    await ui_manager.open_menu(
        menu_id=MenuIDs.goods_sources.sources_list_menu,
        context=MenuContext(),
        environment=message,
    )


@telegram_component.dispatcher.message(Command('expressions'))
async def send_expressions_menu(message: Message, ui_manager: UIManager) -> None:
    await ui_manager.open_menu(
        menu_id=MenuIDs.expressions.situations_list_menu,
        context=MenuContext(),
        environment=message,
    )


@telegram_component.dispatcher.message(Command('plugins'))
async def send_plugins_menu(message: Message, ui_manager: UIManager) -> None:
    await ui_manager.open_menu(
        menu_id=MenuIDs.plugins.plugins_list_menu,
        context=MenuContext(),
        environment=message,
    )


async def main() -> None:
    if app.state is not AppState.READY:
        await app.setup()

    sys.exit(await app.run())


if __name__ == '__main__':
    asyncio.run(main())
