"""What's left as it is, one object at a time, each with an error, while the rest of its node goes
on.

- **A name that changed on one side only**: the live object that's a wanted one's own isn't the one
  it's paired with by address. Its name changed in config without the old name in `previously`, or
  by hand on GitHub, and which was meant is for whoever did it to say. Nothing is removed or made in
  its place.
- **A change of owner, while anything is held** or wasn't built whole: the live object is some other
  object's of the tree, which what isn't built could still declare. Everything declared below the
  one that waits waits with it, as what it's declared in isn't that one's yet.

Whatever is within what's left, as its type says, such as a repo's rulesets, is left with it, live
or wanted: nothing is planned in it or removed from it, as nothing is written to an object whose
name or owner isn't settled."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from treepos.core.codes import Code
from treepos.core.findings import Finding
from treepos.core.paths import NodePath
from treepos.framework.object_type import Key, ObjectType
from treepos.framework.run import Run
from treepos.framework.tree import Wanted
from treepos.phases.reconcile.holds import is_held
from treepos.phases.reconcile.pairing import paired


@dataclass(frozen=True)
class Left:
    planning: list[Wanted[Any]]  # what goes on
    findings: list[Finding]
    kept: frozenset[Key]  # the live objects of what's left, and within it, which nothing removes


def left(
    wanted: Sequence[Wanted[Any]],
    live: Mapping[str, Mapping[str, Any]],
    types: Mapping[str, ObjectType[Any, Any]],
    *,
    settled: bool,
    run: Run,
) -> Left:
    """`wanted` without what's left as it is, given the live objects of each of `types`, by
    address; `settled` is whether everything the tree declares is known, and `run` the run
    planning."""
    planning: list[Wanted[Any]] = []
    findings: list[Finding] = []
    leaving: set[Key] = set()  # what's left, where it's declared and where it is
    waiting: dict[NodePath, None] = {}  # the nodes opened by what waits, which wait with it
    for w in wanted:
        found = live[w.type.name]
        at = paired(w, found)
        if w.own is not None and at != w.own.address:
            findings.append(_name_changed(w, w.own.address, found))
        elif not settled and at is not None and _others(w, found[at], run):
            params = {"type": w.type.name, "address": at}
            findings.append(Finding(Code.OWNER_CHANGE_WAITING, w.node, params))
            if w.declares is not None:
                waiting[w.declares] = None
        else:
            planning.append(w)
            continue
        leaving |= _places(w, found)
    going, leaving = _within_none(planning, leaving, live)
    return Left(
        [w for w in going if not is_held(w.node, waiting)],
        [f for f in findings if not is_held(f.node, waiting)],
        frozenset(_live_within(live, types, leaving)),
    )


def _places(w: Wanted[Any], found: Mapping[str, Any]) -> set[Key]:
    """Where `w` is: the live object it's paired with in `found`, its own, and its address."""
    own = None if w.own is None else w.own.address
    places = (paired(w, found), own, w.type.address(w.model))
    return {(w.type.name, each) for each in places if each is not None}


def _within_none(
    planning: Sequence[Wanted[Any]], leaving: set[Key], live: Mapping[str, Mapping[str, Any]]
) -> tuple[list[Wanted[Any]], set[Key]]:
    """`planning` without what's within what's left, or within what that takes with it, and
    `leaving` with where each it takes is."""
    left_out = set(leaving)
    rest = list(planning)
    while inside := {id(w) for w in rest if set(w.type.within(w.model)) & left_out}:
        for w in rest:
            if id(w) in inside:
                left_out |= _places(w, live[w.type.name])
        rest = [w for w in rest if id(w) not in inside]
    return rest, left_out


def _live_within(
    live: Mapping[str, Mapping[str, Any]],
    types: Mapping[str, ObjectType[Any, Any]],
    leaving: set[Key],
) -> set[Key]:
    """The live objects that are what's left, or are within it or within what that takes with it."""
    found = {(name, at) for name, at in leaving if at in live.get(name, {})}
    left_out = set(leaving)
    while more := {
        (name, at)
        for name, each in live.items()
        for at, obj in each.items()
        if (name, at) not in found and set(types[name].within(obj)) & left_out
    }:
        found |= more
        left_out |= more
    return found


def _others(w: Wanted[Any], live: Any, run: Run) -> bool:
    """Whether `live`, which `w` is paired with, could be another object's of the tree."""
    return w.type.managed(live, run) and not (w.own is not None and w.own.sure)


def _name_changed(w: Wanted[Any], own: str, live: Mapping[str, Any]) -> Finding:
    """The error for `w`, whose own live object is at `own`, saying each way to put it right."""
    type, declared = w.type.name, w.type.address(w.model)
    if declared in live:
        rename, other = f"another {type} on GitHub has that name, so rename that one first", "that"
    else:
        rename, other = f"list {own} in previously to rename it on GitHub", "another"
    problem = (
        f"{rename}, name it {own} here to keep the name it has there, or give this entry a new"
        f" handle if it's {other} {type}"
    )
    params = {"type": type, "live": own, "declared": declared, "problem": problem}
    return Finding(Code.NAME_CHANGED, w.node, params)
