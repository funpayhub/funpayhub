from __future__ import annotations


__all__ = [
    'AutoResponseProperties',
    'CommandNode',
]

from pyconfigtree import Properties, BoolParameter, StringParameter
from pyconfigtree.source.toml import TOMLSource

from conclave.platform.i18n import i

from conclave.app.properties import DynamicNode, DynamicNodesMixin
from conclave.app.properties.meta_keys import PropertiesNodeMetaKeys


class CommandNode(DynamicNode, Properties):
    mark_key = '__command_node__'

    def __init__(self, command: str) -> None:
        super().__init__(
            node_id=command,
            name=command,
            description=i(
                'app-funpay_component-properties-auto_response-name',
                f'Настройки реакции на команду {command}.',
                {'command': command},
            ),
            metadata={
                PropertiesNodeMetaKeys.frontend_allow_deletion: True,
                PropertiesNodeMetaKeys.frontend_show_subnode_values: [
                    ['response_text'],
                ],
            },
        )

        self.reply = self.attach_node(
            BoolParameter(
                node_id='reply',
                name=i('Включить'),
                description=i(
                    'Вкл.: бот отвечает на команду (если указан текст ответа).\n'
                    'Выкл.: бот не отвечает на команду.',
                ),
                default_value=True,
            ),
        )

        self.response_text = self.attach_node(
            StringParameter(
                node_id='response_text',
                name=i('Текст ответа'),
                description=i('Текст ответа на команду.'),
                default_value='',
            ),
        )

        self.case_sensitive = self.attach_node(
            BoolParameter(
                node_id='case_sensitive',
                name=i('Учитывать регистр'),
                description=i(
                    'Вкл.: различает заглавные и строчные.\nВыкл.: регистр игнорируется.',
                ),
                default_value=False,
            ),
        )

        self.ignore_expression_errors = self.attach_node(
            BoolParameter(
                node_id='ignore_expression_errors',
                name=i('Игнорировать ошибки выражений'),
                description=i(
                    'Вкл.: если произошла ошибка в каком-либо форматтере, '
                    'бот подставляет вместо него пустоту.\n'
                    'Выкл.: бот не отправляет сообщение, если произошла ошибка хотя бы в '
                    '1 из форматтеров.',
                ),
                default_value=True,
            ),
        )

        self.react_on_me = self.attach_node(
            BoolParameter(
                node_id='react_on_me',
                name=i('Реагировать, если отправитель - я'),
                description=i(
                    'Вкл.: бот обрабатывает команду, если ее отправили вы.\n'
                    'Выкл.: бот не обрабатывает команду, если ее отправили вы.',
                ),
                default_value=True,
            ),
        )

        self.react_on_others = self.attach_node(
            BoolParameter(
                node_id='react_on_others',
                name=i('Реагировать, если отправитель - не я'),
                description=i(
                    'Вкл.: бот обрабатывает команду, если ее отправили не вы.\n'
                    'Выкл.: бот не обрабатывает команду, если ее отправили не вы.',
                ),
                default_value=True,
            ),
        )


class AutoResponseProperties(DynamicNodesMixin, Properties):
    dynamic_types = (CommandNode,)

    def __init__(self) -> None:
        super().__init__(
            node_id='auto_response',
            name=i('Команды'),
            description=i('nodesc'),
            source=TOMLSource('config/funpay/auto_response.toml'),
            metadata={'emoji': '💬'},
        )

    async def add_command_node(self, command: str, save: bool = True) -> CommandNode:
        return await self.add_dynamic_node(CommandNode, command, save=save)

    def get_command_node(self, command: str) -> CommandNode | None:
        return self.get_dynamic_node(CommandNode, command)
