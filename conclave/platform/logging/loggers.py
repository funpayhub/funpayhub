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
    ui = getLogger('platform.telegram.ui')


class app:  # noqa: N801
    main = getLogger('platform.app.main')


class updates:  # noqa: N801
    installer = getLogger('platform.updates.installer')
    releases = getLogger('platform.updates.releases')


class expressions:  # noqa: N801
    routing = getLogger('platform.expressions.routing')


class plugin:  # noqa: N801
    loader = getLogger('platform.plugins.loader')
    dependencies = getLogger('platform.plugins.dependencies')
    installer = getLogger('platform.plugins.installer')
