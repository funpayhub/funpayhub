from __future__ import annotations


__all__ = [
    'OpenPlugin',
    'TogglePlugin',
    'DeletePlugin',
    'InstallPreparedPlugin',
    'DiscardPreparedPlugin',
    'OpenRepository',
    'OpenRepositoryPlugin',
    'InstallRelease',
]

from conclave.platform.telegram.ui.session_callback_data import SessionCallbackData


class OpenPlugin(SessionCallbackData, identifier='hubplatform.plugins.open_plugin'):
    """Opens the menu of a plugin.

    :param package_name: Package name of the plugin.
    :param duplicate_index: Index in the duplicates of the package.
        ``None`` means the original plugin.
    """

    package_name: str
    duplicate_index: int | None = None


class TogglePlugin(SessionCallbackData, identifier='hubplatform.plugins.set_plugin_enabled'):
    """Enables or disables a plugin."""

    package_name: str
    enabled: bool


class DeletePlugin(SessionCallbackData, identifier='hubplatform.plugins.delete_plugin'):
    """Deletes one copy of a plugin.

    :param path: Path to the plugin folder. Unlike an index, it always means the same copy.
    """

    path: str


class InstallPreparedPlugin(
    SessionCallbackData, identifier='hubplatform.plugins.install_prepared_plugin'
):
    """Installs the plugin from the confirmation menu.

    :param path: Path to the prepared plugin.
    :param return_session_id: Session with the previous menu, or ``None`` if there is none.
    :param overwrite: Replace the installed plugin.
    """

    path: str
    return_session_id: str | None
    overwrite: bool = False


class DiscardPreparedPlugin(
    SessionCallbackData, identifier='hubplatform.plugins.discard_prepared_plugin'
):
    """Cancels the installation of the plugin from the confirmation menu.

    :param path: Path to the prepared plugin.
    :param return_session_id: Session with the previous menu, or ``None`` if there is none.
    """

    path: str
    return_session_id: str | None


class OpenRepository(SessionCallbackData, identifier='hubplatform.plugins.open_repository'):
    """Opens the list of plugins from a repository."""

    repository_id: str


class OpenRepositoryPlugin(
    SessionCallbackData, identifier='hubplatform.plugins.open_repository_plugin'
):
    """Opens the menu of a plugin from a repository."""

    repository_id: str
    package_name: str


class InstallRelease(SessionCallbackData, identifier='hubplatform.plugins.install_release'):
    """Downloads and installs one version of a plugin from a repository."""

    repository_id: str
    package_name: str
    version: str
