from __future__ import annotations

import os
import json
import hashlib
from pathlib import Path

import pytest

from conclave.app.components.funpay_component.images_storage import JSONImagesStorage


pytestmark = pytest.mark.asyncio

USER, OTHER_USER = 1, 2


@pytest.fixture
def path(tmp_path: Path) -> Path:
    return tmp_path / 'images.json'


@pytest.fixture
def storage(path: Path) -> JSONImagesStorage:
    return JSONImagesStorage(path)


@pytest.fixture
def image(tmp_path: Path) -> Path:
    image = tmp_path / 'image.png'
    image.write_bytes(b'image')
    return image


def break_saving(monkeypatch: pytest.MonkeyPatch) -> None:
    def replace(*_: object) -> None:
        raise OSError('disk error')

    monkeypatch.setattr(os, 'replace', replace)


# ------- Adding and getting -------
async def test_stored_image_is_found_by_hash_and_by_id(storage: JSONImagesStorage) -> None:
    await storage.add_image(USER, 'hash', 10)

    assert await storage.get_image_id(USER, 'hash') == 10
    assert await storage.get_hash(USER, 10) == 'hash'


async def test_unknown_image_is_not_found(storage: JSONImagesStorage) -> None:
    await storage.add_image(USER, 'hash', 10)

    assert await storage.get_image_id(USER, 'other') is None
    assert await storage.get_hash(USER, 11) is None


async def test_images_of_users_are_separate(storage: JSONImagesStorage) -> None:
    await storage.add_image(USER, 'hash', 10)
    assert await storage.get_image_id(OTHER_USER, 'hash') is None
    assert await storage.get_hash(OTHER_USER, 10) is None

    await storage.add_image(OTHER_USER, 'hash', 20)
    assert await storage.get_image_id(USER, 'hash') == 10
    assert await storage.get_image_id(OTHER_USER, 'hash') == 20


async def test_new_id_replaces_old_one(storage: JSONImagesStorage) -> None:
    await storage.add_image(USER, 'hash', 10)
    await storage.add_image(USER, 'hash', 11)

    assert await storage.get_image_id(USER, 'hash') == 11
    assert await storage.get_hash(USER, 11) == 'hash'
    assert await storage.get_hash(USER, 10) is None


async def test_new_hash_replaces_old_one(storage: JSONImagesStorage) -> None:
    await storage.add_image(USER, 'old', 10)
    await storage.add_image(USER, 'new', 10)

    assert await storage.get_hash(USER, 10) == 'new'
    assert await storage.get_image_id(USER, 'new') == 10
    assert await storage.get_image_id(USER, 'old') is None


async def test_image_replaces_both_images_it_conflicts_with(
    storage: JSONImagesStorage,
    path: Path,
) -> None:
    await storage.add_image(USER, 'a', 10)
    await storage.add_image(USER, 'b', 20)
    await storage.add_image(USER, 'a', 20)

    assert await storage.get_image_id(USER, 'b') is None
    assert await storage.get_hash(USER, 10) is None
    assert json.loads(path.read_text(encoding='utf-8')) == {'1': {'a': 20}}


async def test_same_image_is_not_saved_again(
    storage: JSONImagesStorage,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await storage.add_image(USER, 'hash', 10)

    break_saving(monkeypatch)  # any attempt to save raises an error
    await storage.add_image(USER, 'hash', 10)


# ------- Removing -------
@pytest.mark.parametrize('key', ['hash', 10], ids=['by_hash', 'by_id'])
async def test_removes_only_requested_image(
    storage: JSONImagesStorage,
    path: Path,
    key: str | int,
) -> None:
    await storage.add_image(USER, 'hash', 10)
    await storage.add_image(USER, 'other', 20)
    await storage.add_image(OTHER_USER, 'hash', 10)

    assert await storage.remove_image(USER, key) is True

    for i in (storage, JSONImagesStorage(path)):
        assert await i.get_image_id(USER, 'hash') is None
        assert await i.get_hash(USER, 10) is None
        assert await i.get_image_id(USER, 'other') == 20
        assert await i.get_image_id(OTHER_USER, 'hash') == 10


@pytest.mark.parametrize('key', ['other', 11, '10'], ids=['hash', 'id', 'id_as_string'])
async def test_removing_unknown_image_changes_nothing(
    storage: JSONImagesStorage,
    key: str | int,
) -> None:
    await storage.add_image(USER, 'hash', 10)

    assert await storage.remove_image(USER, key) is False
    assert await storage.remove_image(OTHER_USER, key) is False
    assert await storage.get_image_id(USER, 'hash') == 10


# ------- Paths to images -------
async def test_hash_is_sha256_of_contents(image: Path) -> None:
    expected = hashlib.sha256(b'image').hexdigest()

    assert JSONImagesStorage.hash_file(image) == expected
    assert JSONImagesStorage.hash_file(str(image)) == expected


async def test_image_is_found_by_path(storage: JSONImagesStorage, image: Path) -> None:
    assert await storage.get_image_id_by_path(USER, image) is None

    await storage.add_image_by_path(USER, image, 10)
    assert await storage.get_image_id_by_path(USER, image) == 10
    assert await storage.get_hash(USER, 10) == storage.hash_file(image)

    assert await storage.remove_image_by_path(USER, image) is True
    assert await storage.remove_image_by_path(USER, image) is False
    assert await storage.get_image_id_by_path(USER, image) is None


async def test_renamed_image_is_found_but_changed_one_is_not(
    storage: JSONImagesStorage,
    image: Path,
) -> None:
    await storage.add_image_by_path(USER, image, 10)

    renamed = image.rename(image.with_name('renamed.png'))
    assert await storage.get_image_id_by_path(USER, renamed) == 10

    renamed.write_bytes(b'changed')
    assert await storage.get_image_id_by_path(USER, renamed) is None


async def test_missing_image_raises_error(storage: JSONImagesStorage, tmp_path: Path) -> None:
    missing = tmp_path / 'missing.png'

    with pytest.raises(FileNotFoundError):
        await storage.get_image_id_by_path(USER, missing)
    with pytest.raises(FileNotFoundError):
        await storage.add_image_by_path(USER, missing, 10)
    with pytest.raises(FileNotFoundError):
        await storage.remove_image_by_path(USER, missing)


# ------- Reading the file -------
async def test_images_are_loaded_from_file(storage: JSONImagesStorage, path: Path) -> None:
    await storage.add_image(USER, 'hash', 10)
    await storage.add_image(OTHER_USER, 'other', 20)
    loaded = JSONImagesStorage(str(path))

    assert loaded.path == path
    assert await loaded.get_image_id(USER, 'hash') == 10
    assert await loaded.get_hash(USER, 10) == 'hash'
    assert await loaded.get_image_id(OTHER_USER, 'other') == 20


async def test_file_is_created_on_first_save(tmp_path: Path) -> None:
    path = tmp_path / 'some' / 'dir' / 'images.json'
    storage = JSONImagesStorage(path)
    assert not path.parent.exists()

    await storage.add_image(USER, 'hash', 10)
    assert json.loads(path.read_text(encoding='utf-8')) == {'1': {'hash': 10}}
    assert list(path.parent.iterdir()) == [path]  # no temporary file left


@pytest.mark.parametrize('content', [None, b'', b' \n'], ids=['missing', 'empty', 'blank'])
async def test_missing_or_empty_file_is_empty_storage(
    path: Path,
    content: bytes | None,
) -> None:
    if content is not None:
        path.write_bytes(content)

    assert await JSONImagesStorage(path).get_image_id(USER, 'hash') is None


@pytest.mark.parametrize(
    'content',
    [
        pytest.param(b'{"1": {"hash": 10}', id='invalid_json'),
        pytest.param(b'\xff\xfe', id='not_utf8'),
        pytest.param(b'[]', id='not_dict'),
        pytest.param(b'{"1": ["hash"]}', id='images_not_dict'),
        pytest.param(b'{"1": {"hash": "10"}}', id='id_is_string'),
        pytest.param(b'{"1": {"hash": null}}', id='id_is_null'),
        pytest.param(b'{"1": {"hash": true}}', id='id_is_bool'),
        pytest.param(b'{"1": {"hash": 10}, "2": null}', id='one_user_is_bad'),
    ],
)
async def test_corrupted_file_is_empty_storage(
    path: Path,
    content: bytes,
) -> None:
    path.write_bytes(content)
    storage = JSONImagesStorage(path)

    assert await storage.get_image_id(USER, 'hash') is None
    assert path.read_bytes() == content  # reading never changes the file

    await storage.add_image(USER, 'new', 20)
    assert json.loads(path.read_text(encoding='utf-8')) == {'1': {'new': 20}}


# ------- Failed saving -------
async def test_failed_saving_changes_nothing(
    storage: JSONImagesStorage,
    path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await storage.add_image(USER, 'hash', 10)
    content = path.read_bytes()
    break_saving(monkeypatch)

    with pytest.raises(OSError, match='disk error'):
        await storage.add_image(USER, 'new', 20)
    with pytest.raises(OSError, match='disk error'):
        await storage.remove_image(USER, 'hash')

    assert await storage.get_image_id(USER, 'new') is None
    assert await storage.get_hash(USER, 20) is None
    assert await storage.get_image_id(USER, 'hash') == 10
    assert await storage.get_hash(USER, 10) == 'hash'
    assert path.read_bytes() == content
    assert list(path.parent.iterdir()) == [path]  # no temporary file left
