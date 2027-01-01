from __future__ import annotations


__all__ = [
    'NodeMetaKeys',
    'PropertiesNodeMetaKeys',
    'ParameterNodeMetaKeys',
]


class NodeMetaKeys:
    frontend_emoji = 'app-properties-frontend_emoji'
    telegram_ui_emoji = 'app-properties-telegram_ui_emoji'


class PropertiesNodeMetaKeys:
    frontend_allow_deletion = 'app-properties-frontend_allow_deletion'
    frontend_show_subnode_values = 'app-properties-frontend_show_subnode_values'


class ParameterNodeMetaKeys:
    expression_situation = 'app-properties-expressions_situation'
