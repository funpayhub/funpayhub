from __future__ import annotations


__all__ = ['PluginsListMeta']

from conclave.platform.telegram.meta import Meta


class PluginsListMeta(Meta, identifier='app-telegram_component-ui-plugins-list'):
    """Marks a message with the plugins list.

    :param session_id: Session of the list, or ``None`` if the list has no session.
    """

    session_id: str | None = None
