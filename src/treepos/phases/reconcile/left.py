"""What's left as it is, one object at a time, each with an error, while the rest of its node goes
on.

- **A name that changed on one side only**: the live object that's a wanted one's own isn't the one
  it's paired with by address. Its name changed in config without the old name in `previously`, or
  by hand on GitHub, and which was meant is for whoever did it to say. Nothing is removed or made in
  its place.
- **A change of owner, while anything is held** or wasn't built whole: the live object is some other
  object's of the tree, which what isn't built could still declare. Everything declared below the
  one that waits waits with it, as what it's declared in isn't that one's yet."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from treepos.core.codes import Code
from treepos.core.findings import Finding
from treepos.core.paths import NodePath
from treepos.framework.object_type import Key
from treepos.framework.run import Run
from treepos.framework.tree import Wanted
from treepos.phases.reconcile.holds import is_held
from treepos.phases.reconcile.pairing import paired


@dataclass(frozen=True)
class Left:
    planning: list[Wanted[Any]]  # what goes on
    findings: list[Finding]
    kept: frozenset[Key]  # the live objects of what's left, which nothing removes


def left(
    wanted: Sequence[Wanted[Any]], live: Mapping[str, Mapping[str, Any]], *, settled: bool, run: Run
) -> Left:
    """`wanted` without what's left as it is, given the live objects of each type, by address;
    `settled` is whether everything the tree declares is known, and `run` the run planning."""
    planning: list[Wanted[Any]] = []
    findings: list[Finding] = []
    kept: set[Key] = set()
    waiting: dict[NodePath, None] = {}  # the nodes that wait with what they're the config of
    for w in wanted:
        found = live[w.type.name]
        at = paired(w, found)
        if w.own is not None and at != w.own.address:
            findings.append(_name_changed(w, w.own.address, found))
            kept |= {(w.type.name, each) for each in (at, w.own.address) if each is not None}
        elif not settled and at is not None and _others(w, found[at], run):
            params = {"type": w.type.name, "address": at}
            findings.append(Finding(Code.OWNER_CHANGE_WAITING, w.node, params))
            if w.settings_node is not None and w.settings_node != w.node:
                waiting[w.settings_node] = None
        else:
            planning.append(w)
    return Left(
        [w for w in planning if not is_held(w.node, waiting)],
        [f for f in findings if not is_held(f.node, waiting)],
        frozenset(kept),
    )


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
