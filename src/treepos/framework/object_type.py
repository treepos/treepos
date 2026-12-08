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
it: a parent team has to be closed. One whose last child the plan removes or moves out is still a
parent in that plan, so the next run makes it what's wanted.

`unowned` is a live one's address once nobody declares the object at its own: a repo's name, where
its marks name an object that's gone. An object with that address among its former ones then takes
it over, a move. A type without it has none.

`clash` says why a wanted object can't have the GitHub name it wants, given every live object by
address, as it will be once the plan's renames have run, and the address it's paired with, or none
if it can: such as a repo's name another repo
has. It holds the node that wants it. `notice` is what a wanted object's pairing is worth telling
whoever reads the plan, such as a claim.

`limits` is what the org doesn't offer a wanted object, given every live object by type, as
`alongside` is: a notice for each setting, such as a wiki on a private repo on GitHub Free, whose
plan is the org's live object's, none if the org offers all it asks for. Its notices are errors, so
nothing is silently unenforced (I10), and the object isn't planned, nor what needs it, an error too:
which half of what it asks for was meant is for its author to say, never the reconciler.

`alongside` is what GitHub makes by itself when an operation runs as an account, each with its
type's name, given the live objects by type: such as a team's creator, made its maintainer. The
reconciler takes it as live, so it's changed or removed like anything else GitHub has.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

from treepos.framework.described import Described
from treepos.framework.notice import Notice

type Key = tuple[str, str]  # an object type's name, and a key within it
type Renames = Mapping[str, Mapping[str, str]]  # by object type, each old address to its new


def _nothing(operation: object) -> tuple[Key, ...]:
    return ()


def _as_is[M](live: M, renames: Renames) -> M:
    return live


def _no_different[M](desired: M) -> M:
    return desired


def _nowhere(live: object) -> tuple[Key, ...]:
    return ()


def _no_clash(desired: object, live: Mapping[str, object], paired: str | None) -> str | None:
    return None


def _nothing_to_say(desired: object, live: object) -> tuple[Notice, ...]:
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
    remove: Callable[[Sequence[M]], tuple[Op, ...]]
    describe: Callable[[Op, str], Described]  # an operation in the org, as the plan writes it
    read_back: Callable[[Described, str], Op]
    unmet: Callable[[Op, Mapping[str, M]], str | None]
    needs: Callable[[Op], tuple[Key, ...]] = _nothing
    provides: Callable[[Op], tuple[Key, ...]] = _nothing
    follow: Callable[[M, Renames], M] = _as_is
    within: Callable[[M], tuple[Key, ...]] = _nowhere
    as_parent: Callable[[M], M] = _no_different
    unowned: Callable[[M], str] | None = None
    clash: Callable[[M, Mapping[str, M], str | None], str | None] = _no_clash
    notice: Callable[[M, M | None], tuple[Notice, ...]] = _nothing_to_say
    limits: Callable[[M, Seen], tuple[Notice, ...]] = _no_limits
    alongside: Callable[[Op, int, Seen], tuple[tuple[str, object], ...]] = _nothing_made
