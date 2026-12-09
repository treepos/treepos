"""The reconcile phase: what the tree wants against what GitHub has, as an ordered plan.

Each wanted object is paired with the live one under its address, or else under a former one from
`previously`, which a live object still under any wanted object's own address, held or not, is never
taken by. Each live object is then taken as it will be once the plan's renames, of every type, have
run, and paired at the address it will have: a team's member follows the team's rename. What differs
is changed; what's missing is made. A live object whose address nobody declares, such as a repo
marked for an object that's gone, is paired where its type says one without an owner is: that's a
move. One paired under a name its object doesn't list is removed and another made: that's a
replacement. While anything is held both wait, the object alone left as it is, as what's held could
still declare the live one. A live object nobody wants is removed, after every other operation and
waiting for each, so a change that fails, such as moving a team off a parent being removed, keeps
anything from being removed. A wanted object is left as it is while the node it's declared in, or
the one its settings are written in, is held, or if it wasn't built whole. Nothing is removed while
any node is held or any object isn't whole: what wasn't built could want anything. A type GitHub
couldn't be read for plans nothing. A wanted object whose name its type says is taken, such as a
repo's another repo has, holds its node; what a type says about a pairing, such as a claim, is a
finding beside the plan.
A wanted object being planned that asks for what the org doesn't offer, such as a wiki on a private
repo on GitHub Free, is an error for each such setting: it's still paired, so its live object isn't
removed, but none of its operations is planned, nor is its rename followed or its pairing told; an
operation of another object that needs what a left-out one provides is left out too, an error of its
own.
What GitHub makes by itself as the plan runs, as the account it's applied as, such as a team's
creator, is live too, once the operation that makes it has run, and is changed or removed.
"""

from collections.abc import Mapping, Sequence
from collections.abc import Set as AbstractSet
from dataclasses import replace
from typing import Any

from treepos.core.codes import Code
from treepos.core.findings import Finding
from treepos.core.live import Unknown
from treepos.core.outcome import Outcome
from treepos.framework.object_type import Key, ObjectType, Renames
from treepos.framework.tree import Wanted
from treepos.phases.observe.runner import Snapshot
from treepos.phases.reconcile.claims import claimed_twice
from treepos.phases.reconcile.holds import held, is_held, reported
from treepos.phases.reconcile.order import in_order, step
from treepos.phases.reconcile.plan import Plan, Planned

type Live = Mapping[str, Mapping[str, Any]]  # the live objects of each type read, by address


def reconcile(
    wanted: Sequence[Wanted[Any]],
    snapshot: Snapshot,
    types: Mapping[str, ObjectType[Any, Any]],
    *,
    findings: Sequence[Finding] = (),
    spared: frozenset[Key] = frozenset(),
    account: int | None = None,
) -> Outcome[Plan]:
    """The plan for `snapshot`'s org. Errors in `findings`, the earlier phases', hold nodes; the
    live objects `spared` names are never removed, whoever declares them, such as the runner's
    own account; `account` is the one the plan is applied as, if it's one."""
    read = {name: each for name, each in snapshot.live.items() if not isinstance(each, Unknown)}
    known = [w for w in wanted if w.type.name in read]
    declared = {(w.type.name, w.type.address(w.model)) for w in known}
    live = _followed(read, types, {}, declared)
    claims = claimed_twice(wanted, live)
    owned = _owned(known, live)
    clashes: list[Finding] = []
    while True:  # a clash holds its node, which pairs nothing, so the rest are paired again
        holds = held((*findings, *claims, *clashes))
        planning = [w for w in known if w.whole and not is_held(w.settings_node or w.node, holds)]
        settled = not holds and all(w.whole for w in wanted)
        later: list[Finding] = []
        if not settled:
            planning, later = _without_waiting(planning, _pair(planning, live, owned), live)
        renames = _renames(planning, _pair(planning, live, owned), live)
        followed = _followed(live, types, renames, declared)
        paired = _pair(planning, followed, _owned(known, followed))
        found = _clashes(planning, paired, followed)
        if not found:
            break
        clashes += found
    if account is not None:
        diffs, _ = _diffs(planning, paired, followed, live)
        made = _made(planning, diffs, account, followed, types)
        if made is not followed:
            followed = made
            paired = _pair(planning, followed, _owned(known, followed))
    limited = [
        Finding(notice.code, w.node, notice.params)
        for w in planning
        for notice in w.type.limits(w.model, live)
    ]
    notices = [
        Finding(notice.code, w.node, notice.params)
        for w, at in zip(planning, paired, strict=True)
        if not _refused(w, live)
        for notice in w.type.notice(w.model, None if at is None else followed[w.type.name][at])
    ]
    diffs, waiting = _diffs(planning, paired, followed, live)
    chains = [
        [step(w.type, Planned(w.type.name, op, w.node)) for op in ops]
        for w, ops in zip(planning, diffs, strict=True)
    ]
    kept = {(w.type.name, at) for w, at in zip(planning, paired, strict=True)}
    changes = in_order(chains)
    everything = tuple(range(len(changes)))
    spares = {
        (name, _at(types[name], read[name][at], declared))
        for name, at in spared
        if at in read.get(name, {})
    }
    removals = _removals(followed, kept | spares, types) if settled else ()
    plan = Plan(snapshot.org, (*changes, *(replace(r, needs=everything) for r in removals)), holds)
    return Outcome(
        plan, (*claims, *clashes, *later, *limited, *waiting, *notices, *reported(holds))
    )


def _refused(w: Wanted[Any], live: Live) -> bool:
    """Whether `w` asks for what the org, of whose live objects `live` holds each type read,
    doesn't offer it, so nothing of it is planned."""
    return bool(w.type.limits(w.model, live))


def _diffs(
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
    refused = [_refused(w, read) for w in planning]
    kept = [[not no] * len(ops) for ops, no in zip(found, refused, strict=True)]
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
        for w, ops, keeps, no in zip(planning, found, kept, refused, strict=True)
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


def _made(
    planning: Sequence[Wanted[Any]],
    diffs: Sequence[tuple[Any, ...]],
    account: int,
    live: Live,
    types: Mapping[str, ObjectType[Any, Any]],
) -> Live:
    """`live`, with what GitHub makes by itself as `diffs` run as `account`, of each type read;
    `live` itself where it makes nothing."""
    made = [
        (name, each)
        for w, ops in zip(planning, diffs, strict=True)
        for op in ops
        for name, each in w.type.alongside(op, account, live)
        if name in live
    ]
    if not made:
        return live
    grown = {name: dict(found) for name, found in live.items()}
    for name, each in made:
        grown[name][types[name].address(each)] = each
    return grown


def _clashes(
    planning: Sequence[Wanted[Any]], paired: Sequence[str | None], live: Live
) -> list[Finding]:
    """Each wanted object whose GitHub name its type says it can't have, as a finding that holds
    the node that wants it."""
    found: list[Finding] = []
    for w, at in zip(planning, paired, strict=True):
        if (problem := w.type.clash(w.model, live[w.type.name], at)) is not None:
            params = {"type": w.type.name, "problem": problem}
            found.append(Finding(Code.NAME_TAKEN_LIVE, w.node, params))
    return found


def _without_waiting(
    planning: Sequence[Wanted[Any]], paired: Sequence[str | None], live: Live
) -> tuple[list[Wanted[Any]], list[Finding]]:
    """`planning` without each object that waits until nothing is held, and an error for each."""
    kept: list[Wanted[Any]] = []
    waiting: list[Finding] = []
    for w, at in zip(planning, paired, strict=True):
        found = None if at is None else _waits(w, live[w.type.name][at], at)
        if found is None:
            kept.append(w)
        else:
            waiting.append(found)
    return kept, waiting


def _waits(w: Wanted[Any], live: Any, at: str) -> Finding | None:
    """Why `w`, paired with `live` at `at`, waits while anything is held, if it does: what's held
    could still declare the live object it takes over, in a move, or removes, in a replacement."""
    if w.type.unowned is None:
        return None
    name = w.type.unowned(live)
    params = {"type": w.type.name, "address": name}
    if at != w.type.address(live):
        return Finding(Code.MOVE_WAITING, w.node, params)
    if name not in w.former:
        return Finding(Code.REPLACEMENT_WAITING, w.node, params)
    return None


def _owned(known: Sequence[Wanted[Any]], live: Live) -> set[tuple[str, str]]:
    """The live addresses some wanted object, held or not, has as its own."""
    owned = {(w.type.name, w.type.address(w.model)) for w in known}
    return {(name, address) for name, address in owned if address in live[name]}


def _pair(
    planning: Sequence[Wanted[Any]], live: Live, owned: set[tuple[str, str]]
) -> list[str | None]:
    """Each wanted object's live address, if any: its own first, then a former one not taken."""
    taken = set(owned)
    paired: list[str | None] = []
    for w in planning:
        address, found = w.type.address(w.model), live[w.type.name]
        at = address if address in found else _former(w, found, taken)
        if at is not None:
            taken.add((w.type.name, at))
        paired.append(at)
    return paired


def _former(w: Wanted[Any], found: Mapping[str, Any], taken: set[tuple[str, str]]) -> str | None:
    return next((f for f in w.former if f in found and (w.type.name, f) not in taken), None)


def _followed(
    live: Live,
    types: Mapping[str, ObjectType[Any, Any]],
    renames: Renames,
    declared: AbstractSet[Key],
) -> Live:
    """Each type's live objects as they'll be once the plan's renames have run, by the address
    each will have then, or its unowned one where that isn't `declared`."""
    followed: dict[str, dict[str, Any]] = {}
    for name, found in live.items():
        type, at = types[name], followed.setdefault(name, {})
        for address, each in found.items():
            after = type.follow(each, renames)
            if (moved := _at(type, after, declared)) in at:
                # Following never makes two live objects one: that's a bug in the type.
                raise ValueError(f"{name}s {address} and another would both be at {moved}")
            at[moved] = after
    return followed


def _at(type: ObjectType[Any, Any], live: Any, declared: AbstractSet[Key]) -> str:
    """Where `live` is paired: its own address, or its unowned one where no object declares that."""
    address = type.address(live)
    if type.unowned is None or (type.name, address) in declared:
        return address
    return type.unowned(live)


def _renames(planning: Sequence[Wanted[Any]], paired: Sequence[str | None], live: Live) -> Renames:
    """Each type's planned renames, old address to new: none of an object the org refuses."""
    renames: dict[str, dict[str, str]] = {w.type.name: {} for w in planning}
    for w, at in zip(planning, paired, strict=True):
        address = w.type.address(w.model)
        if at is not None and at != address and not _refused(w, live):
            renames[w.type.name][at] = address
    return renames


def _removals(
    followed: Live,
    kept: AbstractSet[tuple[str, str | None]],
    types: Mapping[str, ObjectType[Any, Any]],
) -> tuple[Planned, ...]:
    """What nobody wants, removed as it will be once the plan's changes have run, but for what's
    within something removed too, which GitHub removes with it."""
    gone = {
        (name, address): each
        for name, found in followed.items()
        for address, each in found.items()
        if (name, address) not in kept
    }
    removals: list[Planned] = []
    for name in followed:
        type = types[name]
        alone = [
            each
            for (of, _), each in gone.items()
            if of == name and not any(key in gone for key in type.within(each))
        ]
        if alone:
            removals += (Planned(name, op, None) for op in type.remove(alone))
    return tuple(removals)
