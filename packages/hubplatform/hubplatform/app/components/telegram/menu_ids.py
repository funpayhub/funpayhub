from __future__ import annotations


__all__ = ['MenuIDs']


class PropertiesMenuIDs:
    properties_menu = 'hubplatform.properties.properties'
    list_param_menu = 'hubplatform.properties.list_param'
    value_manual_input_menu = 'hubplatform.properties.value_manual_input_form'
    list_new_items_input_menu = 'hubplatform.properties.list_new_items_input_form'


class ExpressionsMenuIDs:
    situations_list_menu = 'hubplatform.expressions.situations'
    expressions_list_menu = 'hubplatform.expressions.list'
    expression_docs_menu = 'hubplatform.expressions.docs'
    guide_menu = 'hubplatform.expressions.guide'


class GoodsSourcesMenuIDs:
    sources_list_menu = 'hubplatform.goods_sources.list'
    source_menu = 'hubplatform.goods_sources.source'
    file_source_input_menu = 'hubplatform.goods_sources.file_source_input'
    source_input_menu = 'hubplatform.goods_sources.source_input'


class PluginsMenuIDs:
    plugins_list_menu = 'hubplatform.plugins.list'
    plugin_menu = 'hubplatform.plugins.plugin'
    confirm_installation_menu = 'hubplatform.plugins.confirm_installation'
    repositories_list_menu = 'hubplatform.plugins.repositories'
    repository_menu = 'hubplatform.plugins.repository'
    repository_plugin_menu = 'hubplatform.plugins.repository_plugin'


class BasicUIMenuIDs:
    manual_change_page_menu = 'hubplatform.basic_ui.manual_change_page_menu'


class MenuIDs:
    properties = PropertiesMenuIDs
    expressions = ExpressionsMenuIDs
    goods_sources = GoodsSourcesMenuIDs
    plugins = PluginsMenuIDs
    basic_ui = BasicUIMenuIDs
