"""What a part that reads the whole tree is given, and what a desired part says: what a kind wants,
what's barred, and what only its node can want."""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from typing import Any

from treepos.core.paths import NodePath
from treepos.framework.built import Built
from treepos.framework.object_type import Key, ObjectType
from treepos.framework.run import Run


@dataclass(frozen=True)
class Own:
    """A live object GitHub says is a wanted one's already, whatever its name, as a repo's marks
    do."""

    address: str
    # Whether what declares it is its own in turn, up to the org. If not, such as while the repo
    # whose config declares it is moving, another object may be what it is.
    sure: bool


@dataclass(frozen=True)
class Wanted[M]:
    type: ObjectType[M, Any]
    model: M
    node: NodePath  # the node it's declared in, which a hold stops planning for
    former: tuple[str, ...] = ()  # addresses a live one may still be under, from `previously`
    # The node it opens, if it opens one, as a repo whose config is a node of its own does: the
    # objects declared there are owned by it, and its settings are written there, so a hold on it
    # stops planning this one too. Always one below `node`.
    declares: NodePath | None = None
    # Whether everything written for it was built. If not, `model` has defaults in place of what
    # wasn't, so nothing is planned for it.
    whole: bool = True
    own: Own | None = None  # the live one that's its own already, where GitHub says


def declarers(wanted: Sequence[Wanted[Any]]) -> list[int | None]:
    """For each of `wanted`, the place among them of the one whose node it's declared in, as a
    repo's config is a node of its own; none where none of them opens it, such as the run's root."""
    opens = {w.declares: index for index, w in enumerate(wanted) if w.declares is not None}
    return [opens.get(w.node) for w in wanted]


@dataclass(frozen=True)
class Barred:
    """A live object a desired part bars, such as someone the org suspends, which reconcile removes
    first (`phases/reconcile/runner.py`)."""

    key: Key


@dataclass(frozen=True)
class OnlyHere:
    """A type only the node of the object saying so can want, such as an org's members, whose
    removals reconcile waits on that node for alone (`phases/reconcile/removals.py`). Two nodes
    saying so of one type is a bug in their kinds."""

    type: ObjectType[Any, Any]


@dataclass(frozen=True)
class TreeContext:
    """What a part may read beyond its own object: the tree it's in."""

    tree: Built

    def of_kind(self, kind: str) -> Iterator[Built]:
        """Every object of `kind` in the tree, in tree order: each pass-through before the
        object it stands around."""
        return _of_kind(self.tree, kind)


@dataclass(frozen=True)
class DesiredContext(TreeContext):
    """What a desired part may read too: the run it's planned in."""

    run: Run


def _of_kind(built: Built, kind: str) -> Iterator[Built]:
    yield from (w for w in built.wrapped_by if w.placed.definition.name == kind)
    if built.placed.definition.name == kind:
        yield built
    for child in built.children:
        yield from _of_kind(child.built, kind)
