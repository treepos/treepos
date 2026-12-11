"""What GitHub makes by itself as the plan runs, as the account it's applied as."""

from dataclasses import dataclass
from typing import Any

from tests.support.toy_type import toy_type

from treepos.core.paths import NodePath
from treepos.framework.object_type import ObjectType, Seen
from treepos.framework.tree import Wanted
from treepos.phases.reconcile.made import made


@dataclass(frozen=True)
class Make:
    team: str


@dataclass(frozen=True)
class Member:
    team: str
    account: int


def alongside(op: Any, account: int, live: Seen) -> tuple[tuple[str, object], ...]:
    return (("member", Member(op.team, account)),)


TEAMS: ObjectType[str, Any] = toy_type(
    "team", lambda t: t, lambda d, live: () if live else (Make(d),), alongside=alongside
)
MEMBERS: ObjectType[Member, Any] = toy_type(
    "member", lambda m: f"{m.team}/{m.account}", lambda d, live: ()
)
TYPES = {"team": TEAMS, "member": MEMBERS}
DEVS = [Wanted(TEAMS, "devs", NodePath(("acme",)))]


def test_what_an_operation_makes_alongside_is_live_too_at_its_address() -> None:
    live = {"team": {}, "member": {"ops/1": Member("ops", 1)}}
    grown = made(DEVS, [(Make("devs"),)], 7, live, TYPES)
    assert grown["member"] == {"ops/1": Member("ops", 1), "devs/7": Member("devs", 7)}
    assert live["member"] == {"ops/1": Member("ops", 1)}  # what it was given is left as it was


def test_where_nothing_is_made_of_a_type_read_the_live_objects_are_as_given() -> None:
    live = {"team": {"devs": "devs"}}  # members weren't read
    assert made(DEVS, [(Make("devs"),)], 7, live, TYPES) is live
    assert made(DEVS, [()], 7, {"team": {}, "member": {}}, TYPES) == {"team": {}, "member": {}}
