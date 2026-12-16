"""How a run reads live objects: each as its type reads it from what an adapter read as GitHub
shows it, and which the tree manages, as each type says."""

from collections.abc import Mapping
from typing import Any

from treepos.catalogue import OBJECT_TYPES
from treepos.framework.object_type import ObjectType, Unreadable
from treepos.framework.run import Run
from treepos.ports.github import Managed, Reader, ReadError


class _AsRead:
    """A reader whose objects are read as their type says, a `ReadError` for one it can't be."""

    def __init__(self, object_type: ObjectType[Any, Any], reader: Reader[Any]) -> None:
        self._type, self._reader = object_type, reader

    def read(self, org: str) -> Mapping[str, Any]:
        try:
            return {at: self._type.as_read(live) for at, live in self._reader.read(org).items()}
        except Unreadable as error:
            raise ReadError(f"{org}'s {error}") from error


def as_read(readers: Mapping[str, Reader[Any]]) -> dict[str, Reader[Any]]:
    """`readers`, each reading its objects as its type says."""
    return {name: _AsRead(OBJECT_TYPES[name], reader) for name, reader in readers.items()}


def managed_by(run: Run) -> Managed:
    """Which live objects `run`'s tree manages: what an adapter is told to read in full, as it
    reads them. One that can't be read as its type says isn't, and its read fails."""

    def managed(type_name: str, live: Any) -> bool:
        object_type = OBJECT_TYPES[type_name]
        try:
            return object_type.managed(object_type.as_read(live), run)
        except Unreadable:
            return False

    return managed
