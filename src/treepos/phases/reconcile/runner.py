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
removed, but none of its operations is planned (`diffs.py`), nor is its rename followed or its
pairing told.
What a type spares (`ObjectType.spare`), such as the runner repo or the runner's own account, is
never removed, whoever declares it, and even if it's barred; what it says of them is a finding for
the run's root.
What GitHub makes by itself as the plan runs, such as a team's creator, is live too (`made.py`).
"""

from collections.abc import Mapping, Sequence
from collections.abc import Set as AbstractSet
from dataclasses import replace
from typing import Any

from treepos.core.findings import Finding
from treepos.core.live import Unknown
from treepos.core.outcome import Outcome
from treepos.core.paths import NodePath
from treepos.framework.object_type import Key, ObjectType, Renames
from treepos.framework.run import Run
from treepos.framework.tree import Wanted, declarers
from treepos.phases.observe.runner import Snapshot
from treepos.phases.reconcile.claims import claimed_twice
from treepos.phases.reconcile.diffs import operations, refused
from treepos.phases.reconcile.holds import held, is_held, reported
from treepos.phases.reconcile.left import left
from treepos.phases.reconcile.live import Live
from treepos.phases.reconcile.made import made
from treepos.phases.reconcile.order import in_order, step
from treepos.phases.reconcile.pairing import paired as pair
from treepos.phases.reconcile.plan import Plan, Planned
from treepos.phases.reconcile.removals import node_settled, remove_barred, remove_unwanted


def reconcile(
    wanted: Sequence[Wanted[Any]],
    snapshot: Snapshot,
    types: Mapping[str, ObjectType[Any, Any]],
    *,
    findings: Sequence[Finding] = (),
    barred: frozenset[Key] = frozenset(),
    wanted_alone: Mapping[str, NodePath] | None = None,
    run: Run,
) -> Outcome[Plan]:
    """The plan for `snapshot`'s org. Errors in `findings`, the earlier phases', hold nodes; the
    live objects `barred` names are removed first, whatever is held, such as someone suspended, but
    for what a type spares; `wanted_alone` names each type only one node can want, with that node;
    `run` is the run planning, applied as its account, if it's one."""
    live = {name: each for name, each in snapshot.live.items() if not isinstance(each, Unknown)}
    wanted = _owned(wanted, live, run)
    known = [w for w in wanted if w.type.name in live]
    meant = _meant(known, live)
    spares = [types[name].spare(found, meant.get(name, set()), run) for name, found in live.items()]
    spared = {(name, at) for name, s in zip(live, spares, strict=True) for at in s.addresses}
    claims = claimed_twice(wanted, live)
    holds = held((*findings, *claims))
    settled = not holds and all(w.whole for w in wanted)
    ready = [w for w in known if w.whole and not is_held(w.declares or w.node, holds)]
    leaving = left(ready, live, types, settled=settled, run=run)
    planning = leaving.planning
    followed, shifted = _followed(live, types, _renames(planning, live))
    if run.account is not None:
        diffs, _ = operations(planning, _pair(planning, followed), followed, live)
        grown = made(planning, diffs, run.account, followed, types)
        shifted |= _born(grown, followed)
        followed = grown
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
        if not refused(w, live)
        for notice in w.type.notice(
            w.model, None if at is None else followed[w.type.name][at], unwanted[w.type.name], run
        )
    ]
    diffs, waiting = operations(planning, paired, followed, live)
    out = barred - spared
    barring = remove_barred(followed, out, types, run, shifted)
    chains = [[step(types[each.type], each)] for each in barring]
    chains += [
        [
            step(w.type, Planned(w.type.name, op, verified=(w.type.name, at) not in shifted))
            for op in ops
        ]
        for w, ops, at in zip(planning, diffs, paired, strict=True)
    ]
    kept = {(w.type.name, at) for w, at in zip(planning, paired, strict=True)}
    changes = in_order(chains)
    everything = tuple(range(len(changes)))
    staying = kept | leaving.kept | spared
    alone: Mapping[str, NodePath] = {} if wanted_alone is None else wanted_alone
    removable = {
        name: found
        for name, found in followed.items()
        if settled or (name in alone and node_settled(name, alone[name], wanted, planning, holds))
    }
    removals = remove_unwanted(removable, staying, out, types, run, shifted)
    told = [
        Finding(notice.code, run.root, notice.params)
        for r in removals
        for notice in types[r.type].removing(r.operation)
    ]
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
            *told,
            *reported(holds),
        ),
    )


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
        of_type = [wanted[i] for i in indexes]
        owned = of_type[0].type.own(of_type, declarers(of_type), live[name], run)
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


def _followed(
    live: Live, types: Mapping[str, ObjectType[Any, Any]], renames: Renames
) -> tuple[Live, set[Key]]:
    """Each type's live objects as they'll be once the plan's renames have run, by the address
    each will have then, and the keys, by then, of those the renames change: what the plan's
    starting state doesn't hold as the plan will find it."""
    followed: dict[str, dict[str, Any]] = {}
    shifted: set[Key] = set()
    for name, found in live.items():
        type, at = types[name], followed.setdefault(name, {})
        for address, each in found.items():
            after = type.follow(each, renames)
            if (moved := type.address(after)) in at:
                # Following never makes two live objects one: that's a bug in the type.
                raise ValueError(f"{name}s {address} and another would both be at {moved}")
            at[moved] = after
            if after != each:
                shifted.add((name, moved))
    return followed, shifted


def _born(grown: Live, followed: Live) -> set[Key]:
    """The keys of what GitHub makes by itself as the plan runs: in `grown`, not in `followed`."""
    return {(name, at) for name, found in grown.items() for at in found if at not in followed[name]}


def _renames(planning: Sequence[Wanted[Any]], live: Live) -> Renames:
    """Each type's planned renames, old address to new: none of an object the org refuses."""
    renames: dict[str, dict[str, str]] = {w.type.name: {} for w in planning}
    for w, at in zip(planning, _pair(planning, live), strict=True):
        address = w.type.address(w.model)
        if at is not None and at != address and not refused(w, live):
            renames[w.type.name][at] = address
    return renames
