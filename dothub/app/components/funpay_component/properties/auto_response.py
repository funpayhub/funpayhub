from __future__ import annotations


__all__ = [
    'AutoResponseProperties',
    'CommandNode',
]

from pyconfigtree import Properties, BoolParameter, StringParameter
from hubplatform.i18n import I18nString
from pyconfigtree.source.toml import TOMLSource
from hubplatform.app.properties_meta import PropertiesNodeMetaKeys

from dothub.app.properties import DynamicNode, DynamicNodesMixin


class CommandNode(DynamicNode, Properties):
    mark_key = '__command_node__'

    def __init__(self, command: str) -> None:
        super().__init__(
            node_id=command,
            name=command,
            description=I18nString(
                key='funpayhub.properties.funpay_component.auto_response.name',
                fallback=f'Настройки реакции на команду {command}.',
                kwargs={'command': command},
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
                name=I18nString('Включить'),
                description=I18nString(
                    'Вкл.: бот отвечает на команду (если указан текст ответа).\n'
                    'Выкл.: бот не отвечает на команду.',
                ),
                default_value=True,
            ),
        )

        self.response_text = self.attach_node(
            StringParameter(
                node_id='response_text',
                name=I18nString('Текст ответа'),
                description=I18nString('Текст ответа на команду.'),
                default_value='',
            ),
        )

        self.case_sensitive = self.attach_node(
            BoolParameter(
                node_id='case_sensitive',
                name=I18nString('Учитывать регистр'),
                description=I18nString(
                    'Вкл.: различает заглавные и строчные.\nВыкл.: регистр игнорируется.',
                ),
                default_value=False,
            ),
        )

        self.ignore_expression_errors = self.attach_node(
            BoolParameter(
                node_id='ignore_expression_errors',
                name=I18nString('Игнорировать ошибки выражений'),
                description=I18nString(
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
                name=I18nString('Реагировать, если отправитель - я'),
                description=I18nString(
                    'Вкл.: бот обрабатывает команду, если ее отправили вы.\n'
                    'Выкл.: бот не обрабатывает команду, если ее отправили вы.',
                ),
                default_value=True,
            ),
        )

        self.react_on_others = self.attach_node(
            BoolParameter(
                node_id='react_on_others',
                name=I18nString('Реагировать, если отправитель - не я'),
                description=I18nString(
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
            name=I18nString('Команды'),
            description=I18nString('nodesc'),
            source=TOMLSource('config/funpay/auto_response.toml'),
            metadata={'emoji': '💬'},
        )

    async def add_command_node(self, command: str) -> CommandNode:
        return await self.attach_node_with_hooks(CommandNode(command))

    def get_command_node(self, command: str) -> CommandNode | None:
        key = CommandNode.generate_id(command)
        node = self.get_node([key], _raise=False)

        if not isinstance(node, CommandNode):
            return None
        return node
