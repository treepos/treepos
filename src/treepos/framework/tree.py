"""What a part that reads the whole tree is given, and what a desired part says a kind wants."""

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

from treepos.core.paths import NodePath
from treepos.framework.built import Built
from treepos.framework.object_type import ObjectType


@dataclass(frozen=True)
class Wanted[M]:
    type: ObjectType[M, Any]
    model: M
    node: NodePath  # the node it's declared in, which a hold stops planning for
    former: tuple[str, ...] = ()  # addresses a live one may still be under, from `previously`


@dataclass(frozen=True)
class TreeContext:
    """What a part may read beyond its own object: the tree it's in."""

    tree: Built

    def of_kind(self, kind: str) -> Iterator[Built]:
        """Every object of `kind` in the tree, in tree order."""
        return _of_kind(self.tree, kind)


def _of_kind(built: Built, kind: str) -> Iterator[Built]:
    if built.placed.definition.name == kind:
        yield built
    for child in built.children:
        yield from _of_kind(child.built, kind)
