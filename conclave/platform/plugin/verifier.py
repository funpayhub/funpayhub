from __future__ import annotations


__all__ = ['PluginVerifier']

import json
from typing import Final
from hashlib import file_digest
from pathlib import Path
from collections.abc import Iterator, Sequence

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from conclave.platform.i18n import I18nString
from conclave.platform.logging.loggers import plugin as plugin_loggers

from .stages import VerifiedPlugin, IdentifiedPlugin
from .exceptions import PluginVerificationError


logger: Final = plugin_loggers.loader

FILES_LIST: Final = 'files.json'
SIGNATURE: Final = 'files.json.sig'
PYCACHE: Final = '__pycache__'


class PluginVerifier:
    def __init__(self, trusted_keys: Sequence[Ed25519PublicKey]) -> None:
        self._trusted_keys = tuple(trusted_keys)

    def verify(self, plugin: IdentifiedPlugin) -> VerifiedPlugin:
        """Check the signature and the files of the plugin.

        This method skips ``__pycache__``, so Python must not read it when it imports plugins.

        :param plugin: Plugin to check.
        :return: ``True`` if the plugin is official, ``False`` if it is not signed.
        :raises PluginVerificationError: If the signature is not trusted, the files are
            modified or the check fails.
        """
        try:
            if not (plugin.path / SIGNATURE).exists():
                logger.debug(
                    I18nString('platform-plugins-logs-not_signed', 'Plugin %s is not signed.'),
                    plugin.manifest.package,
                )
                return VerifiedPlugin.from_identified_plugin(plugin, False)

            files_list = (plugin.path / FILES_LIST).read_bytes()
            self._check_signature(plugin, files_list)
            self._check_files(plugin, json.loads(files_list))
        except PluginVerificationError:
            raise
        except Exception as e:
            raise PluginVerificationError(plugin) from e
        logger.debug(
            I18nString(
                'platform-plugins-logs-signed',
                'Plugin %s has a trusted signature, and its files are not modified.',
            ),
            plugin.manifest.package,
        )
        return VerifiedPlugin.from_identified_plugin(plugin, True)

    def is_signed(self, plugin: IdentifiedPlugin) -> bool:
        """Check only the signature of the plugin, not its files.

        :param plugin: Plugin to check.
        :return: ``True`` if the plugin has a signature made with a trusted key.
        :raises PluginVerificationError: If it is not possible to read the signature.
        """
        try:
            self._check_signature(plugin, (plugin.path / FILES_LIST).read_bytes())
        except FileNotFoundError, PluginVerificationError:
            return False
        except Exception as e:
            raise PluginVerificationError(
                plugin,
                msg=f'Unable to read the signature of plugin {plugin.path}: {e}',
            ) from e
        return True

    def _check_signature(self, plugin: IdentifiedPlugin, files_list: bytes) -> None:
        signature = (plugin.path / SIGNATURE).read_bytes()
        for key in self._trusted_keys:
            try:
                key.verify(signature, files_list)
            except InvalidSignature:
                continue
            return

        raise PluginVerificationError(
            plugin,
            msg=f'Plugin {plugin.path} is not signed with a trusted key.',
        )

    def _check_files(self, plugin: IdentifiedPlugin, expected: dict[str, str]) -> None:
        actual = {i.relative_to(plugin.path).as_posix(): i for i in _find_files(plugin.path)}
        del actual[FILES_LIST], actual[SIGNATURE]

        modified = actual.keys() ^ expected.keys()
        for name in actual.keys() & expected.keys():
            with actual[name].open('rb') as f:
                if file_digest(f, 'sha256').hexdigest() != expected[name]:
                    modified.add(name)

        if modified:
            raise PluginVerificationError(
                plugin,
                msg=f'Plugin {plugin.path} is modified: {", ".join(sorted(modified))}.',
            )


def _find_files(folder: Path) -> Iterator[Path]:
    """Return all files in ``folder``, except for the files in ``__pycache__`` folders.

    A link to a folder counts as a file.
    """
    for i in folder.iterdir():
        if i.is_symlink() or i.is_junction() or not i.is_dir():
            yield i
        elif i.name != PYCACHE:
            yield from _find_files(i)
