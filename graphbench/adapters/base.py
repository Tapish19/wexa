from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterable
from typing import Any


class GraphAdapter(ABC):
    def __init__(self, key: str, display_name: str):
        self.key = key
        self.display_name = display_name

    @abstractmethod
    def ping(self) -> None: ...

    @abstractmethod
    def close(self) -> None: ...

    @abstractmethod
    def reset(self) -> None: ...

    @abstractmethod
    def setup_schema(self) -> None: ...

    @abstractmethod
    def load_nodes(self, rows: list[dict]) -> None: ...

    @abstractmethod
    def load_relationships(self, rows: list[dict]) -> None: ...

    @abstractmethod
    def counts(self) -> tuple[int, int]: ...

    @abstractmethod
    def point_lookup(self, user_id: int) -> Any: ...

    @abstractmethod
    def filtered_lookup(self, bucket: int, limit: int) -> Any: ...

    @abstractmethod
    def traversal(self, user_id: int, depth: int) -> Any: ...

    @abstractmethod
    def aggregation(self) -> Any: ...

    @abstractmethod
    def mixed_read(self, user_id: int) -> Any: ...

    @abstractmethod
    def mixed_write(self, user_id: int, value: int) -> Any: ...

    def footprint(self) -> dict[str, Any]:
        return {"observable": False, "notes": "not observable through the benchmark client"}

    @staticmethod
    def consume(value: Iterable | Any) -> None:
        if value is None:
            return
        if isinstance(value, (str, bytes, int, float, bool, dict)):
            return
        try:
            list(value)
        except TypeError:
            return
