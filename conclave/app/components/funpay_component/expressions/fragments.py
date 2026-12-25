from __future__ import annotations


__all__ = [
    'FunPayComponentFragment',
    'FunPayImageFragment',
]


from conclave.platform.expressions.fragments import Fragment


class FunPayComponentFragment(Fragment): ...


class FunPayImageFragment(FunPayComponentFragment):
    def __init__(self, image_id: int) -> None:
        self._image_id = image_id

    @property
    def image_id(self) -> int:
        return self._image_id

    @property
    def url(self) -> str:
        return f'https://s.funpay.com/{self._image_id}'
