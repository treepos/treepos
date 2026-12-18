"""Which live objects are removed: what's barred, and what nobody wants, as it will be once the
plan's changes have run; and whether the one node that alone can want a type is settled, so what of
that type nobody wants may be removed."""

from collections.abc import Iterator, Mapping, Sequence
from collections.abc import Set as AbstractSet
from typing import Any

from treepos.core.paths import NodePath
from treepos.framework.object_type import Key, ObjectType
from treepos.framework.run import Run
from treepos.framework.tree import Wanted
from treepos.phases.reconcile.holds import is_held
from treepos.phases.reconcile.live import Live
from treepos.phases.reconcile.plan import Planned


def node_settled(
    name: str,
    node: NodePath,
    wanted: Sequence[Wanted[Any]],
    planning: Sequence[Wanted[Any]],
    holds: Mapping[NodePath, object],
) -> bool:
    """Whether `node`, which alone can want objects of type `name`, isn't held, and it wants each of
    them wanted, every one of which is being planned."""
    planned = {id(w) for w in planning}
    mine = [w for w in wanted if w.type.name == name]
    return not is_held(node, holds) and all(w.node == node and id(w) in planned for w in mine)


def remove_barred(
    live: Live,
    out: AbstractSet[Key],
    types: Mapping[str, ObjectType[Any, Any]],
    run: Run,
    shifted: AbstractSet[Key],
) -> Iterator[Planned]:
    """The removal of each live object `out` names, not verified where the plan moves or makes it
    (`shifted`)."""
    for name, found in live.items():
        barred = {
            (name, address): each for address, each in found.items() if (name, address) in out
        }
        yield from _removed(name, barred, types[name], run, shifted)


def remove_unwanted(
    followed: Live,
    kept: AbstractSet[tuple[str, str | None]],
    out: AbstractSet[Key],
    types: Mapping[str, ObjectType[Any, Any]],
    run: Run,
    shifted: AbstractSet[Key],
) -> tuple[Planned, ...]:
    """What nobody wants, removed as it will be once the plan's changes have run, but for what's
    `out` by then, and what's within something removed, which GitHub removes with it; not verified
    where the plan moves or makes it (`shifted`)."""
    gone = {
        (name, address): each
        for name, found in followed.items()
        for address, each in found.items()
        if (name, address) not in kept
    }
    removals: list[Planned] = []
    for name in followed:
        type = types[name]
        alone = {
            (of, at): each
            for (of, at), each in gone.items()
            if of == name
            and (of, at) not in out
            and not any(key in gone for key in type.within(each))
        }
        removals += _removed(name, alone, type, run, shifted)
    return tuple(removals)


def _removed(
    name: str,
    found: Mapping[Key, Any],
    type: ObjectType[Any, Any],
    run: Run,
    shifted: AbstractSet[Key],
) -> Iterator[Planned]:
    """The removal of these objects of type `name`, by key: those `shifted` apart, not verified,
    as each removal is independent of the others."""
    plain = [each for key, each in found.items() if key not in shifted]
    moved = [each for key, each in found.items() if key in shifted]
    for objects, verified in ((plain, True), (moved, False)):
        if objects:
            yield from (Planned(name, op, verified=verified) for op in type.remove(objects, run))
