from __future__ import annotations


__all__ = [
    'NodeMetaKeys',
    'PropertiesNodeMetaKeys',
    'ParameterNodeMetaKeys',
]


class NodeMetaKeys:
    frontend_emoji = 'hubplatform:frontend_emoji'
    telegram_ui_emoji = 'hubplatform:telegram_ui_emoji'


class PropertiesNodeMetaKeys:
    frontend_allow_deletion = 'hubplatform:frontend-allow-deletion'
    frontend_show_subnode_values = 'hubplatform:frontend-show-subnode-values'


class ParameterNodeMetaKeys:
    expression_situation = 'hubplatform:expressions-situation'
