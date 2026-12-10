"""The reconcile phase: what the tree wants against what GitHub has, as an ordered plan.

Each wanted object of a type read is first given what's its own already, as its type says
(`ObjectType.own`), such as a repo's owner. Each is then paired with the live one under its address,
or else under a former one from `previously`. Each live object is then taken as it will be once the
plan's renames, of every type, have run, and paired at the address it will have: a team's member
follows the team's rename. What differs is changed; what's missing is made. Some objects are left as
they are, each with an error, and the rest of their node goes on (`left.py`). A live object nobody
wants is removed, after every other operation and waiting for each, so a change that fails, such as
moving a team off a parent being removed, keeps anything from being removed. A wanted object is left
as it is while the node it's declared in, or the one its settings are written in, is held, or if it
wasn't built whole. Nothing is removed while any node is held or any object isn't whole: what wasn't
built could want anything. What only one node can want, such as an org's members, waits for that
node alone: while it's held, or wants one it can't plan yet, or another node wants one, none of that
type is removed. What's barred, such as someone suspended, is the exception: it's removed first,
waiting for nothing, whatever is held. A type GitHub couldn't be read for plans nothing. What a type
says about a pairing, such as a claim, is a finding beside the plan.
A wanted object being planned that asks for what the org doesn't offer, such as a wiki on a private
repo on GitHub Free, is an error for each such setting: it's still paired, so its live object isn't
removed, but none of its operations is planned, nor is its rename followed or its pairing told; an
operation of another object that needs what a left-out one provides is left out too, an error of its
own.
What a type spares (`ObjectType.spare`), such as the runner repo, is never removed either, and what
it says of them is a finding for the run's root.
What GitHub makes by itself as the plan runs, as the account it's applied as, such as a team's
creator, is live too, once the operation that makes it has run, and is changed or removed.
"""

from collections.abc import Iterator, Mapping, Sequence
from collections.abc import Set as AbstractSet
from dataclasses import replace
from typing import Any

from treepos.core.codes import Code
from treepos.core.findings import Finding
from treepos.core.live import Unknown
from treepos.core.outcome import Outcome
from treepos.core.paths import NodePath
from treepos.framework.object_type import Key, ObjectType, Renames
from treepos.framework.run import Run
from treepos.framework.tree import Wanted
from treepos.phases.observe.runner import Snapshot
from treepos.phases.reconcile.claims import claimed_twice
from treepos.phases.reconcile.holds import held, is_held, reported
from treepos.phases.reconcile.left import left
from treepos.phases.reconcile.order import in_order, step
from treepos.phases.reconcile.pairing import paired as pair
from treepos.phases.reconcile.plan import Plan, Planned

type Live = Mapping[str, Mapping[str, Any]]  # the live objects of each type read, by address


def reconcile(
    wanted: Sequence[Wanted[Any]],
    snapshot: Snapshot,
    types: Mapping[str, ObjectType[Any, Any]],
    *,
    findings: Sequence[Finding] = (),
    spared: frozenset[Key] = frozenset(),
    barred: frozenset[Key] = frozenset(),
    wanted_alone: Mapping[str, NodePath] | None = None,
    account: int | None = None,
    run: Run,
) -> Outcome[Plan]:
    """The plan for `snapshot`'s org. Errors in `findings`, the earlier phases', hold nodes; the
    live objects `spared` names are never removed, whoever declares them, such as the runner's
    own account; the others `barred` names are removed first, whatever is held, such as someone
    suspended; `wanted_alone` names each type only one node can want, with that node;
    `account` is the one the plan is applied as, if it's one; `run` is the run planning."""
    live = {name: each for name, each in snapshot.live.items() if not isinstance(each, Unknown)}
    wanted = _owned(wanted, live, run)
    known = [w for w in wanted if w.type.name in live]
    meant = _meant(known, live)
    spares = [types[name].spare(found, meant.get(name, set()), run) for name, found in live.items()]
    spared |= {(name, at) for name, s in zip(live, spares, strict=True) for at in s.addresses}
    claims = claimed_twice(wanted, live)
    holds = held((*findings, *claims))
    settled = not holds and all(w.whole for w in wanted)
    ready = [w for w in known if w.whole and not is_held(w.declares or w.node, holds)]
    leaving = left(ready, live, settled=settled, run=run)
    planning = leaving.planning
    followed = _followed(live, types, _renames(planning, live))
    if account is not None:
        diffs, _ = _diffs(planning, _pair(planning, followed), followed, live)
        followed = _made(planning, diffs, account, followed, types)
    paired = _pair(planning, followed)
    unwanted = _unwanted(live, meant, spared)
    limited = [
        Finding(notice.code, w.node, notice.params)
        for w in planning
        for notice in w.type.limits(w.model, live)
    ]
    notices = [
        Finding(notice.code, w.node, notice.params)
        for w, at in zip(planning, paired, strict=True)
        if not _refused(w, live)
        for notice in w.type.notice(
            w.model, None if at is None else followed[w.type.name][at], unwanted[w.type.name], run
        )
    ]
    diffs, waiting = _diffs(planning, paired, followed, live)
    out = barred - spared
    chains = [[step(types[each.type], each)] for each in _barred(followed, out, types, run)]
    chains += [
        [step(w.type, Planned(w.type.name, op, w.node)) for op in ops]
        for w, ops in zip(planning, diffs, strict=True)
    ]
    kept = {(w.type.name, at) for w, at in zip(planning, paired, strict=True)}
    changes = in_order(chains)
    everything = tuple(range(len(changes)))
    staying = kept | leaving.kept | spared
    alone: Mapping[str, NodePath] = {} if wanted_alone is None else wanted_alone
    removable = {
        name: found
        for name, found in followed.items()
        if settled or (name in alone and _ready(name, alone[name], wanted, planning, holds))
    }
    removals = _removals(removable, staying, out, types, run)
    plan = Plan(snapshot.org, (*changes, *(replace(r, needs=everything) for r in removals)), holds)
    return Outcome(
        plan,
        (
            *(Finding(n.code, run.root, n.params) for s in spares for n in s.notices),
            *claims,
            *leaving.findings,
            *limited,
            *waiting,
            *notices,
            *reported(holds),
        ),
    )


def _ready(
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


def _pair(planning: Sequence[Wanted[Any]], live: Live) -> list[str | None]:
    """Each wanted object's live address, if any."""
    return [pair(w, live[w.type.name]) for w in planning]


def _owned(wanted: Sequence[Wanted[Any]], live: Live, run: Run) -> list[Wanted[Any]]:
    """`wanted`, each of a type read given what's its own already, as its type says, in order."""
    by_type: dict[str, list[int]] = {}
    for index, w in enumerate(wanted):
        if w.type.name in live:
            by_type.setdefault(w.type.name, []).append(index)
    done = list(wanted)
    for name, indexes in by_type.items():
        owned = wanted[indexes[0]].type.own([wanted[i] for i in indexes], live[name], run)
        for index, each in zip(indexes, owned, strict=True):
            done[index] = each
    return done


def _meant(known: Sequence[Wanted[Any]], live: Live) -> dict[str, set[str]]:
    """The address of each live object of each type that a wanted one is or owns, held or not."""
    meant: dict[str, set[str]] = {}
    for w in known:
        at = pair(w, live[w.type.name])
        own = None if w.own is None else w.own.address
        meant.setdefault(w.type.name, set()).update(a for a in (at, own) if a is not None)
    return meant


def _unwanted(
    live: Live, meant: Mapping[str, AbstractSet[str]], spared: AbstractSet[Key]
) -> dict[str, list[Any]]:
    """The live objects of each type that no wanted one is or owns, but for those never removed."""
    return {
        name: [
            each
            for at, each in found.items()
            if at not in meant.get(name, ()) and (name, at) not in spared
        ]
        for name, found in live.items()
    }


def _followed(live: Live, types: Mapping[str, ObjectType[Any, Any]], renames: Renames) -> Live:
    """Each type's live objects as they'll be once the plan's renames have run, by the address
    each will have then."""
    followed: dict[str, dict[str, Any]] = {}
    for name, found in live.items():
        type, at = types[name], followed.setdefault(name, {})
        for address, each in found.items():
            after = type.follow(each, renames)
            if (moved := type.address(after)) in at:
                # Following never makes two live objects one: that's a bug in the type.
                raise ValueError(f"{name}s {address} and another would both be at {moved}")
            at[moved] = after
    return followed


def _renames(planning: Sequence[Wanted[Any]], live: Live) -> Renames:
    """Each type's planned renames, old address to new: none of an object the org refuses."""
    renames: dict[str, dict[str, str]] = {w.type.name: {} for w in planning}
    for w, at in zip(planning, _pair(planning, live), strict=True):
        address = w.type.address(w.model)
        if at is not None and at != address and not _refused(w, live):
            renames[w.type.name][at] = address
    return renames


def _barred(
    live: Live, out: AbstractSet[Key], types: Mapping[str, ObjectType[Any, Any]], run: Run
) -> Iterator[Planned]:
    """The removal of each live object `out` names."""
    for name, found in live.items():
        barred = [each for address, each in found.items() if (name, address) in out]
        if barred:
            yield from (Planned(name, op, None) for op in types[name].remove(barred, run))


def _removals(
    followed: Live,
    kept: AbstractSet[tuple[str, str | None]],
    out: AbstractSet[Key],
    types: Mapping[str, ObjectType[Any, Any]],
    run: Run,
) -> tuple[Planned, ...]:
    """What nobody wants, removed as it will be once the plan's changes have run, but for what's
    `out` by then, and what's within something removed, which GitHub removes with it."""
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
            for (of, at), each in gone.items()
            if of == name
            and (of, at) not in out
            and not any(key in gone for key in type.within(each))
        ]
        if alone:
            removals += (Planned(name, op, None) for op in type.remove(alone, run))
    return tuple(removals)
