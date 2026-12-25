from __future__ import annotations


__all__ = ['PluginsListMeta']

from hubplatform.telegram.meta import Meta


class PluginsListMeta(Meta, identifier='hubplatform_plugins_list'):
    """Marks a message with the plugins list.

    :param session_id: Session of the list, or ``None`` if the list has no session.
    """

    session_id: str | None = None
