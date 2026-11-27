"""Ordering: each operation after every other in the plan that provides what it needs.

Each operation names those it waits for, so one that fails skips only what depends on it: the
one before it in its chain, and each that provides a key it needs.

One wanted object's operations stay in the order its diff gave them. Otherwise operations keep
the order they came in, so a plan reads in tree order wherever nothing makes one wait.

A type provides each key once at most, and its needs never loop: a team's keys, its slugs, keep
both, as no slug is claimed twice and a tree's parents can't loop. Operations that wait on each
other are a bug in their type, and fail loudly.

No operation waits for a key to be freed, such as a slug a rename leaves: a wanted object pairs
with the live one under its own address first, so nothing planned makes or renames to an address
that's live, and only a live address is freed.
"""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Any

from treepos.framework.object_type import ObjectType
from treepos.phases.reconcile.plan import Planned

type Key = tuple[str, str]  # an object type's name, and a key within it


@dataclass(frozen=True)
class Step:
    planned: Planned
    needs: frozenset[Key]
    provides: frozenset[Key]


def step(type: ObjectType[Any, Any], planned: Planned) -> Step:
    def keyed(keys: tuple[str, ...]) -> frozenset[Key]:
        return frozenset((type.name, key) for key in keys)

    return Step(
        planned, keyed(type.needs(planned.operation)), keyed(type.provides(planned.operation))
    )


def in_order(chains: Sequence[Sequence[Step]]) -> tuple[Planned, ...]:
    """The steps of `chains`, each chain in its own order, each step after what it needs."""
    pending = [list(chain) for chain in chains if chain]
    waiting = Counter(key for chain in pending for each in chain for key in each.provides)
    provided: dict[Key, list[int]] = {}  # the positions of the steps done that provide each key
    last: dict[int, int] = {}  # each chain's last step done, by the chain's id
    done: list[Planned] = []
    while pending:
        chain = next((c for c in pending if _ready(c[0], waiting)), None)
        if chain is None:
            stuck = ", ".join(repr(c[0].planned.operation) for c in pending)
            raise ValueError(f"these operations wait on each other: {stuck}")
        first = chain.pop(0)
        before = {last[id(chain)]} if id(chain) in last else set[int]()
        needs = before.union(*(provided.get(key, ()) for key in first.needs))
        for key in first.provides:
            provided.setdefault(key, []).append(len(done))
        waiting.subtract(first.provides)
        last[id(chain)] = len(done)
        done.append(replace(first.planned, needs=tuple(sorted(needs))))
        if not chain:
            pending.remove(chain)
    return tuple(done)


def _ready(first: Step, waiting: Counter[Key]) -> bool:
    return all(waiting[key] == (key in first.provides) for key in first.needs)
