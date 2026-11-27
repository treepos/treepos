"""A GitHub object type, as the phases see it: how one is addressed, diffed, removed and ordered.

Each type fills it in with its own model and operations, `ObjectType[Team, TeamOperation]`, so the
reconciler handles every type the same way without naming any.

An operation's `needs` and `provides` are keys within its type, such as a team's slug: one waits
for every other in the plan that provides a key it needs. A key nothing in the plan provides is
taken to be live already. Keys across types come with the first type that needs another's.

`describe` is an operation as the plan format writes it, and `read_back` reads one back from it, a
`PlanError` for one that isn't the type's. `unmet` says why an operation's precondition doesn't
hold against the live objects now, by address, or none if it does: apply re-checks it before
each write.

`follow` is a live object as GitHub will have it once the plan's renames, old address to new,
have run, such as a team still under its renamed parent, so the diff plans no move for it.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

from treepos.framework.described import Described


def _nothing(operation: object) -> tuple[str, ...]:
    return ()


def _as_is[M](live: M, renames: Mapping[str, str]) -> M:
    return live


@dataclass(frozen=True, kw_only=True)
class ObjectType[M, Op]:
    name: str
    address: Callable[[M], str]  # what GitHub tells two of the type apart by, such as a slug
    diff: Callable[[M, M | None], tuple[Op, ...]]  # desired and live: the operations between them
    # The live ones nobody declares: operations independent of each other, as each runs alone.
    remove: Callable[[Sequence[M]], tuple[Op, ...]]
    describe: Callable[[Op, str], Described]  # an operation in the org, as the plan writes it
    read_back: Callable[[Described, str], Op]
    unmet: Callable[[Op, Mapping[str, M]], str | None]
    needs: Callable[[Op], tuple[str, ...]] = _nothing
    provides: Callable[[Op], tuple[str, ...]] = _nothing
    follow: Callable[[M, Mapping[str, str]], M] = _as_is
