"""Each planned object's operations against its live one. None is planned for one that asks for
what the org doesn't offer, nor, in turn, any operation of another that needs what a left-out one
provides, each such other object an error of its own.
"""

from collections.abc import Sequence
from collections.abc import Set as AbstractSet
from typing import Any

from treepos.core.codes import Code
from treepos.core.findings import Finding
from treepos.framework.object_type import Key
from treepos.framework.tree import Wanted
from treepos.phases.reconcile.live import Live


def refused(w: Wanted[Any], live: Live) -> bool:
    """Whether `w` asks for what the org, of whose live objects `live` holds each type read,
    doesn't offer it, so nothing of it is planned."""
    return bool(w.type.limits(w.model, live))


def operations(
    planning: Sequence[Wanted[Any]], paired: Sequence[str | None], live: Live, read: Live
) -> tuple[list[tuple[Any, ...]], list[Finding]]:
    """Each wanted object's operations, a parent's as its type says a parent has to be, against the
    live one it's paired with, if any: none for one asking for what the org, as `read`, doesn't
    offer, and none that needs what one of those, or of the operations left out for it, provides;
    and an error for each other object that loses one."""
    parents = _parents(planning, live)
    models = [
        w.type.as_parent(w.model) if (w.type.name, w.type.address(w.model)) in parents else w.model
        for w in planning
    ]
    found = [
        w.type.diff(model, None if at is None else live[w.type.name][at])
        for w, model, at in zip(planning, models, paired, strict=True)
    ]
    refusing = [refused(w, read) for w in planning]
    kept = [[not no] * len(ops) for ops, no in zip(found, refusing, strict=True)]
    missing: set[Key] = set()
    while True:  # what a left-out operation provides leaves out what needs it, in turn
        gone = {
            key
            for w, ops, keeps in zip(planning, found, kept, strict=True)
            for op, keep in zip(ops, keeps, strict=True)
            if not keep
            for key in w.type.provides(op)
        }
        if gone <= missing:
            break
        missing |= gone
        for w, ops, keeps in zip(planning, found, kept, strict=True):
            for i, op in enumerate(ops):
                keeps[i] = keeps[i] and not missing & set(w.type.needs(op))
    waiting = [
        _waiting(w, ops, missing)
        for w, ops, keeps, no in zip(planning, found, kept, refusing, strict=True)
        if not no and not all(keeps)
    ]
    diffs = [
        tuple(op for op, keep in zip(ops, keeps, strict=True) if keep)
        for ops, keeps in zip(found, kept, strict=True)
    ]
    return diffs, waiting


def _parents(planning: Sequence[Wanted[Any]], live: Live) -> set[Key]:
    """The key of each object that another of its own type, planned or live, is within."""
    types = {w.type.name: w.type for w in planning}
    each = [(w.type, w.model) for w in planning]
    each += [(type, model) for name, type in types.items() for model in live[name].values()]
    return {key for type, model in each for key in type.within(model) if key[0] == type.name}


def _waiting(w: Wanted[Any], ops: tuple[Any, ...], missing: AbstractSet[Key]) -> Finding:
    """The error for `w`, an operation of which needs what isn't planned, in `missing`."""
    needed = sorted({f"{t} {k}" for op in ops for t, k in w.type.needs(op) if (t, k) in missing})
    problem = f"it needs {', '.join(needed)}, which isn't planned"
    params = {"type": w.type.name, "name": w.type.address(w.model), "problem": problem}
    return Finding(Code.PLAN_LIMITATION, w.node, params)
