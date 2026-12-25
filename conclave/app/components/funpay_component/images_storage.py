from __future__ import annotations


__all__ = ['ImagesStorage', 'JSONImagesStorage']


import os
import json
import hashlib
from abc import ABC, abstractmethod
from pathlib import Path

from conclave.loggers import funpay_component as logger


class ImagesStorage(ABC):
    """Storage of the FunPay images uploaded by the hub: ``image hash <-> image id``.

    Images are stored per FunPay user (account).
    """

    @abstractmethod
    async def add_image(self, user_id: int, image_hash: str, image_id: int) -> None:
        """Stores an image of the user. Overwrites the image if it is already stored.

        :param user_id: FunPay user (account) ID.
        :param image_hash: Hash of the image.
        :param image_id: ID of the image uploaded to FunPay.
        """

    @abstractmethod
    async def remove_image(self, user_id: int, image: str | int) -> bool:
        """Removes an image of the user by its hash (``str``) or by its id (``int``).

        :param user_id: FunPay user (account) ID.
        :param image: Hash (``str``) or ID (``int``) of the image.

        :return: ``True`` if an image has been removed, ``False`` if there was no such image.
        """

    @abstractmethod
    async def get_hash(self, user_id: int, image_id: int) -> str | None:
        """Returns the hash of the user's image by its id.

        :param user_id: FunPay user (account) ID.
        :param image_id: ID of the image uploaded to FunPay.

        :return: Hash of the image or ``None`` if the image is not stored.
        """

    @abstractmethod
    async def get_image_id(self, user_id: int, image_hash: str) -> int | None:
        """Returns the id of the user's image by its hash.

        :param user_id: FunPay user (account) ID.
        :param image_hash: Hash of the image.

        :return: ID of the image uploaded to FunPay or ``None`` if the image is not stored.
        """

    @staticmethod
    def hash_file(path: Path | str) -> str:
        """Returns the hash of the image file: SHA-256 of its contents (hex digest).

        The hash depends on the contents only, so a moved or renamed file keeps its hash.

        :param path: Path to the image file.

        :raises OSError: If the file can't be read (e.g. ``FileNotFoundError``).
        """
        with Path(path).open('rb') as f:
            return hashlib.file_digest(f, 'sha256').hexdigest()

    async def get_image_id_by_path(self, user_id: int, path: Path | str) -> int | None:
        """Returns the id of the user's image by the path to the image file.

        :param user_id: FunPay user (account) ID.
        :param path: Path to the image file.

        :return: ID of the image uploaded to FunPay or ``None`` if the image is not stored.
        """
        return await self.get_image_id(user_id, self.hash_file(path))

    async def add_image_by_path(self, user_id: int, path: Path | str, image_id: int) -> None:
        """Stores an image of the user by the path to the image file.

        Overwrites the image if it is already stored.

        :param user_id: FunPay user (account) ID.
        :param path: Path to the image file.
        :param image_id: ID of the image uploaded to FunPay.
        """
        await self.add_image(user_id, self.hash_file(path), image_id)

    async def remove_image_by_path(self, user_id: int, path: Path | str) -> bool:
        """Removes an image of the user by the path to the image file.

        :param user_id: FunPay user (account) ID.
        :param path: Path to the image file.

        :return: ``True`` if an image has been removed, ``False`` if there was no such image.
        """
        return await self.remove_image(user_id, self.hash_file(path))


class JSONImagesStorage(ImagesStorage):
    """Stores images of all users in a single JSON file.

    File format: ``{user_id: {image_hash: image_id, ...}, ...}``.

    Methods are ``async`` only to satisfy the interface: all the work is synchronous.
    Every change is saved to the file atomically (temporary file + replace).
    A file that can't be parsed or has an unexpected format is treated as empty.
    """

    def __init__(self, path: Path | str) -> None:
        """Loads the storage from the file.

        :param path: Path to the JSON file. The file (and its parent directories) is created
            on the first save. A missing file is an empty storage.
        """
        self._path = Path(path)

        self._data = self._read()
        self._ids = {
            user_id: {i: h for h, i in images.items()} for user_id, images in self._data.items()
        }

    @property
    def path(self) -> Path:
        """Path to the JSON file of the storage."""
        return self._path

    async def add_image(self, user_id: int, image_hash: str, image_id: int) -> None:
        images = self._images(user_id)
        if images.get(image_hash) == image_id:
            return

        # An image can't be stored under two hashes (or two ids), so the old entries are dropped.
        new_images = {h: i for h, i in images.items() if h != image_hash and i != image_id}
        new_images[image_hash] = image_id
        self._commit(user_id, new_images)

    async def remove_image(self, user_id: int, image: str | int) -> bool:
        images = self._images(user_id)
        image_hash = image if isinstance(image, str) else self._hashes(user_id).get(image)

        if image_hash not in images:
            return False

        self._commit(user_id, {h: i for h, i in images.items() if h != image_hash})
        return True

    async def get_hash(self, user_id: int, image_id: int) -> str | None:
        return self._hashes(user_id).get(image_id)

    async def get_image_id(self, user_id: int, image_hash: str) -> int | None:
        return self._images(user_id).get(image_hash)

    def _images(self, user_id: int) -> dict[str, int]:
        """Returns ``{image_hash: image_id}`` of the user. User IDs are ``str`` keys in JSON."""
        return self._data.get(str(user_id), {})

    def _hashes(self, user_id: int) -> dict[int, str]:
        """Returns ``{image_id: image_hash}`` of the user (reversed :meth:`_images`)."""
        return self._ids.get(str(user_id), {})

    def _commit(self, user_id: int, images: dict[str, int]) -> None:
        """Saves the new images of the user and, only if it succeeded, applies them."""
        data = {**self._data, str(user_id): images}
        self._save(data)
        self._data = data
        self._ids[str(user_id)] = {i: h for h, i in images.items()}

    def _read(self) -> dict[str, dict[str, int]]:
        """Reads the file. A missing or empty file, as well as a bad one, is an empty storage."""
        try:
            raw = self._path.read_text(encoding='utf-8')
        except FileNotFoundError:
            return {}
        except UnicodeDecodeError as e:
            return self._bad_file(str(e))

        if not raw.strip():
            return {}

        try:
            data = json.loads(raw)
        except json.JSONDecodeError as e:
            return self._bad_file(str(e))

        if not isinstance(data, dict) or not all(
            isinstance(images, dict)
            and all(isinstance(i, int) and not isinstance(i, bool) for i in images.values())
            for images in data.values()
        ):
            return self._bad_file('expected {user_id: {image_hash: image_id}}')
        return data

    def _bad_file(self, reason: str) -> dict[str, dict[str, int]]:
        """Logs a warning about the bad file and returns an empty storage."""
        logger.warning(
            'Images storage %s is corrupted (%s). It will be treated as empty.',
            self._path,
            reason,
        )
        return {}

    def _save(self, data: dict[str, dict[str, int]]) -> None:
        """Atomically saves the data: writes a temporary file, then replaces the real one.

        The temporary file is removed if saving failed, the real file stays untouched.
        """
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self._path.with_name(f'{self._path.name}.tmp')

        try:
            with tmp_path.open('w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, self._path)
        except BaseException:
            tmp_path.unlink(missing_ok=True)
            raise
