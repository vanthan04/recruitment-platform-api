from __future__ import annotations

from typing import Any


class _Unset:
    """A field the caller did not send (``undefined`` in TypeScript), as opposed to
    one explicitly set to ``None`` (``null``)."""

    _instance: _Unset | None = None

    def __new__(cls) -> _Unset:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __repr__(self) -> str:
        return "UNSET"

    def __bool__(self) -> bool:
        return False


UNSET: Any = _Unset()
