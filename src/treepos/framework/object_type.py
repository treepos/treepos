"""A GitHub object type, as the phases see it: how one is addressed, diffed, removed and ordered.

Each type fills it in with its own model and operations, `ObjectType[Team, TeamOperation]`, so the
reconciler handles every type the same way without naming any.

An operation's `needs` and `provides` are keys, each an object type's name and a key within it,
such as `("team", "devs")`: one waits for every other in the plan that provides a key it needs,
of its own type or another's. A key nothing in the plan provides is taken to be live already.

`describe` is an operation as the plan format writes it, and `read_back` reads one back from it, a
`PlanError` for one that isn't the type's. `unmet` says why an operation's precondition doesn't
hold against the live objects now, by address, or none if it does: apply re-checks it before
each write.

`follow` is a live object as GitHub will have it once the plan's renames have run, each type's old
address to new, such as a team still under its renamed parent, or a member still in a renamed
team, so it's paired where it will be and no change is planned that GitHub makes itself. Two live
objects never follow to one address. A type whose address follows another's, as a member's
follows its team's, takes no former addresses: its objects are added and removed, never renamed.

`within` is what GitHub keeps one inside, and removes it with, by key, such as a child team's
parent, or a team member's team and their org membership; what nobody declares is removed only
where nothing it's within is removed too.

`as_parent` is what a wanted object has to be while another of its type, planned or live, is within
it: a parent team has to be closed. One whose last child the plan removes or moves out, or whose
child's node is held, is still a parent in that plan, so a later run makes it what's wanted.

`as_read` is a live object as the model has it, read from what its adapter read of GitHub as GitHub
shows it: a repo's marks from its custom property values. An `Unreadable` says it can't be read as
the model, which is never an absence (I6).

`remove`, `managed` and `notice` are given the run (`run.py`), such as the runner repo a removal
spares.

`managed` is whether a live one is some object's of the tree already, such as a repo marked
managed: taking it over from that object waits while anything is held.

`notice` is what a wanted object's pairing is worth telling whoever reads the plan, such as a claim,
given the live ones of its type nobody wants, such as one it may have been renamed from.

`removing` is what a removal the plan holds is worth telling whoever reads it, such as protection
it takes away: only what the plan removes, never what's held, kept or removed with what it's
within.

`limits` is what the org doesn't offer a wanted object, given every live object by type, as
`alongside` is: a notice for each setting, such as a wiki on a private repo on GitHub Free, whose
plan is the org's live object's, none if the org offers all it asks for. Its notices are errors, so
nothing is silently unenforced (I10), and the object isn't planned, nor what needs it, an error too:
which half of what it asks for was meant is for its author to say, never the reconciler.

`own` is the wanted objects of the type, each with what's its own already among the live ones by
address, such as a repo's owner and the live repo its marks say is its, given which of them each is
declared by, if one is (`tree.declarers`): the first thing reconcile does with a type it read.

`spare` is the live objects of the type no plan removes, whoever declares them, with a notice for
the root about them, given which live ones the tree declares, such as the runner repo, with a
warning where it's undeclared.

`alongside` is what GitHub makes by itself when an operation runs as an account, each with its
type's name, given the live objects by type: such as a team's creator, made its maintainer. The
reconciler takes it as live, so it's changed or removed like anything else GitHub has.
"""

from collections.abc import Callable, Mapping, Sequence, Set
from dataclasses import dataclass
from typing import TYPE_CHECKING

from treepos.framework.described import Described
from treepos.framework.notice import Notice
from treepos.framework.run import Run

if TYPE_CHECKING:  # what's wanted names its type, so it's named here only for types
    from treepos.framework.tree import Wanted


class Unreadable(Exception):
    """A live object that can't be read as the model, which is never read as absent."""


type Key = tuple[str, str]  # an object type's name, and a key within it
type Renames = Mapping[str, Mapping[str, str]]  # by object type, each old address to its new


def _nothing(operation: object) -> tuple[Key, ...]:
    return ()


def _as_is[M](live: M, renames: Renames) -> M:
    return live


def _no_different[M](desired: M) -> M:
    return desired


def _as_found[M](live: M) -> M:
    return live


def _nowhere(live: object) -> tuple[Key, ...]:
    return ()


@dataclass(frozen=True)
class Spared:
    """What a type's `spare` says: the addresses of the live objects no plan removes, and its
    notices."""

    addresses: frozenset[str] = frozenset()
    notices: tuple[Notice, ...] = ()


def _owned_already[M](
    wanted: Sequence[Wanted[M]], declared_by: Sequence[int | None], live: Mapping[str, M], run: Run
) -> tuple[Wanted[M], ...]:
    return tuple(wanted)


def _none_spared(live: Mapping[str, object], declared: Set[str], run: Run) -> Spared:
    return Spared()


def _nobodys(live: object, run: Run) -> bool:
    return False


def _nothing_to_say(
    desired: object, live: object, unwanted: Sequence[object], run: Run
) -> tuple[Notice, ...]:
    return ()


def _nothing_to_tell(operation: object) -> tuple[Notice, ...]:
    return ()


type Seen = Mapping[str, Mapping[str, object]]  # the live objects of each type, by address


def _no_limits(desired: object, live: Seen) -> tuple[Notice, ...]:
    return ()


def _nothing_made(operation: object, account: int, live: Seen) -> tuple[tuple[str, object], ...]:
    return ()


@dataclass(frozen=True, kw_only=True)
class ObjectType[M, Op]:
    name: str
    address: Callable[[M], str]  # what GitHub tells two of the type apart by, such as a slug
    diff: Callable[[M, M | None], tuple[Op, ...]]  # desired and live: the operations between them
    # The live ones nobody declares: operations independent of each other, as each runs alone.
    remove: Callable[[Sequence[M], Run], tuple[Op, ...]]
    describe: Callable[[Op, str], Described]  # an operation in the org, as the plan writes it
    read_back: Callable[[Described, str], Op]
    unmet: Callable[[Op, Mapping[str, M]], str | None]
    as_read: Callable[[M], M] = _as_found
    needs: Callable[[Op], tuple[Key, ...]] = _nothing
    provides: Callable[[Op], tuple[Key, ...]] = _nothing
    follow: Callable[[M, Renames], M] = _as_is
    within: Callable[[M], tuple[Key, ...]] = _nowhere
    as_parent: Callable[[M], M] = _no_different
    managed: Callable[[M, Run], bool] = _nobodys
    notice: Callable[[M, M | None, Sequence[M], Run], tuple[Notice, ...]] = _nothing_to_say
    removing: Callable[[Op], tuple[Notice, ...]] = _nothing_to_tell
    limits: Callable[[M, Seen], tuple[Notice, ...]] = _no_limits
    alongside: Callable[[Op, int, Seen], tuple[tuple[str, object], ...]] = _nothing_made
    own: Callable[
        [Sequence[Wanted[M]], Sequence[int | None], Mapping[str, M], Run], tuple[Wanted[M], ...]
    ] = _owned_already
    spare: Callable[[Mapping[str, M], Set[str], Run], Spared] = _none_spared
