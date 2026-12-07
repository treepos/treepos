"""What a part that reads the whole tree is given, and what a desired part says a kind wants."""

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

from treepos.core.paths import NodePath
from treepos.framework.built import Built
from treepos.framework.identity import Identity
from treepos.framework.object_type import ObjectType


@dataclass(frozen=True)
class Wanted[M]:
    type: ObjectType[M, Any]
    model: M
    node: NodePath  # the node it's declared in, which a hold stops planning for
    former: tuple[str, ...] = ()  # addresses a live one may still be under, from `previously`
    # The node whose content sets it, where that's another, such as a repo's config's: a hold on
    # it stops planning too.
    content: NodePath | None = None
    # Whether all that's written for it was built. If not, `model` has its address and no more to
    # go by, so nothing is planned for it.
    whole: bool = True


@dataclass(frozen=True)
class TreeContext:
    """What a part may read beyond its own object: the tree it's in, and its identity on GitHub
    where a run knows it."""

    tree: Built
    identity: Identity | None = None

    def of_kind(self, kind: str) -> Iterator[Built]:
        """Every object of `kind` in the tree, in tree order: each pass-through before the
        object it stands around."""
        return _of_kind(self.tree, kind)


def _of_kind(built: Built, kind: str) -> Iterator[Built]:
    yield from (w for w in built.wrapped_by if w.placed.definition.name == kind)
    if built.placed.definition.name == kind:
        yield built
    for child in built.children:
        yield from _of_kind(child.built, kind)
