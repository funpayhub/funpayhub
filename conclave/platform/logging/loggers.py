from __future__ import annotations


__all__ = [
    'telegram',
    'app',
    'updates',
    'expressions',
    'plugin',
]

from logging import getLogger


class telegram:  # noqa: N801
    ui = getLogger('hubplatform.telegram.ui')


class app:  # noqa: N801
    main = getLogger('hubplatform.app.main')


class updates:  # noqa: N801
    installer = getLogger('hubplatform.updates.installer')


class expressions:  # noqa: N801
    routing = getLogger('hubplatform.expressions.routing')


class plugin:  # noqa: N801
    loader = getLogger('hubplatform.plugins.loader')
    dependencies = getLogger('hubplatform.plugins.dependencies')
    installer = getLogger('hubplatform.plugins.installer')
