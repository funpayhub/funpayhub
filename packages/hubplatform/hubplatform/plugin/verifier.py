from __future__ import annotations


__all__ = ['PluginVerifier']

import json
from typing import Final
from shutil import rmtree
from hashlib import file_digest
from pathlib import Path
from collections.abc import Iterator, Sequence

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from .stages import IdentifiedPlugin
from .exceptions import PluginVerificationError


FILES_LIST: Final = 'files.json'
SIGNATURE: Final = 'files.json.sig'
PYCACHE: Final = '__pycache__'


class PluginVerifier:
    def __init__(self, trusted_keys: Sequence[Ed25519PublicKey]) -> None:
        self._trusted_keys = tuple(trusted_keys)

    def verify(self, plugin: IdentifiedPlugin) -> bool:
        """Check the signature and the files of the plugin.

        This method deletes the bytecode cache of an official plugin.

        :param plugin: Plugin to check.
        :return: ``True`` if the plugin is official, ``False`` if it is not signed.
        :raises PluginVerificationError: If the signature is not trusted or the
            files are modified.
        """
        if not (plugin.path / SIGNATURE).exists():
            return False

        files_list = (plugin.path / FILES_LIST).read_bytes()
        self._check_signature(plugin, files_list)
        self._check_files(plugin, json.loads(files_list))

        # Python can run cached bytecode without a look at the source file.
        for i in list(plugin.path.rglob(PYCACHE)):
            rmtree(i)
        return True

    def is_signed(self, plugin: IdentifiedPlugin) -> bool:
        """Check only the signature of the plugin, not its files.

        :param plugin: Plugin to check.
        :return: ``True`` if the plugin has a signature made with a trusted key.
        """
        try:
            self._check_signature(plugin, (plugin.path / FILES_LIST).read_bytes())
        except FileNotFoundError, PluginVerificationError:
            return False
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
            plugin, msg=f'Plugin {plugin.path} is not signed with a trusted key.'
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
    """Return all files in ``folder``, except the bytecode cache.

    A link to a folder counts as a file.
    """
    for i in folder.iterdir():
        if i.is_symlink() or i.is_junction() or not i.is_dir():
            yield i
        elif i.name != PYCACHE:
            yield from _find_files(i)
