from __future__ import annotations


__all__ = [
    'OpenPluginCallback',
    'TogglePluginCallback',
    'DeletePluginCallback',
    'InstallPreparedPluginCallback',
    'DiscardPreparedPluginCallback',
    'OpenRepositoryCallback',
    'OpenRepositoryPluginCallback',
    'InstallReleaseCallback',
]

from conclave.platform.telegram.ui.session_callback_data import SessionCallbackData


class OpenPluginCallback(
    SessionCallbackData,
    identifier='app-telegram_component-ui-plugins-open_plugin',
):
    """Opens the menu of a plugin.

    :param package_name: Package name of the plugin.
    :param duplicate_index: Index in the duplicates of the package.
        ``None`` means the original plugin.
    """

    package_name: str
    duplicate_index: int | None = None


class TogglePluginCallback(
    SessionCallbackData,
    identifier='app-telegram_component-ui-plugins-set_plugin_enabled',
):
    """Enables or disables a plugin."""

    package_name: str
    enabled: bool


class DeletePluginCallback(
    SessionCallbackData,
    identifier='app-telegram_component-ui-plugins-delete_plugin',
):
    """Deletes one copy of a plugin.

    :param path: Path to the plugin folder. Unlike an index, it always means the same copy.
    """

    path: str


class InstallPreparedPluginCallback(
    SessionCallbackData,
    identifier='app-telegram_component-ui-plugins-install_prepared_plugin',
):
    """Installs the plugin from the confirmation menu.

    :param path: Path to the prepared plugin.
    :param return_session_id: Session with the previous menu, or ``None`` if there is none.
    :param overwrite: Replace the installed plugin.
    """

    path: str
    return_session_id: str | None
    overwrite: bool = False


class DiscardPreparedPluginCallback(
    SessionCallbackData,
    identifier='app-telegram_component-ui-plugins-discard_prepared_plugin',
):
    """Cancels the installation of the plugin from the confirmation menu.

    :param path: Path to the prepared plugin.
    :param return_session_id: Session with the previous menu, or ``None`` if there is none.
    """

    path: str
    return_session_id: str | None


class OpenRepositoryCallback(
    SessionCallbackData,
    identifier='app-telegram_component-ui-plugins-open_repository',
):
    """Opens the list of plugins from a repository."""

    repository_id: str


class OpenRepositoryPluginCallback(
    SessionCallbackData,
    identifier='app-telegram_component-ui-plugins-open_repository_plugin',
):
    """Opens the menu of a plugin from a repository."""

    repository_id: str
    package_name: str


class InstallReleaseCallback(
    SessionCallbackData,
    identifier='app-telegram_component-ui-plugins-install_release',
):
    """Downloads and installs one version of a plugin from a repository."""

    repository_id: str
    package_name: str
    version: str
