"""Which live objects are removed, and whether the one node that alone wants a type is settled."""

from dataclasses import dataclass
from typing import Any

from tests.support.toy_type import RUN, toy_type

from treepos.core.codes import Code
from treepos.core.paths import NodePath
from treepos.framework.object_type import ObjectType
from treepos.framework.run import Run
from treepos.framework.tree import Wanted
from treepos.phases.reconcile.plan import Planned
from treepos.phases.reconcile.removals import node_settled, remove_barred, remove_unwanted

ACME = NodePath(("acme",))
TEAMS = ACME.child("teams")


@dataclass(frozen=True)
class Dir:
    name: str
    parent: str | None = None


@dataclass(frozen=True)
class Drop:
    names: tuple[str, ...]


def remove(lives: Any, run: Run) -> tuple[Drop, ...]:
    return (Drop(tuple(d.name for d in lives)),)


DIRS: ObjectType[Dir, Any] = toy_type(
    "dir",
    lambda d: d.name,
    lambda desired, live: (),
    remove=remove,
    within=lambda d: (("dir", d.parent),) if d.parent else (),
)
LIVE = {"dir": {"a": Dir("a"), "b": Dir("b", parent="a"), "c": Dir("c")}}


def test_each_barred_one_is_removed() -> None:
    removed = list(remove_barred(LIVE, {("dir", "c")}, {"dir": DIRS}, RUN))
    assert removed == [Planned("dir", Drop(("c",)), None)]


def test_what_isnt_kept_is_removed_but_what_goes_with_what_its_within() -> None:
    removed = remove_unwanted(LIVE, {("dir", "c")}, set(), {"dir": DIRS}, RUN)
    assert removed == (Planned("dir", Drop(("a",)), None),)  # b goes with a, so isn't removed


def test_what_is_out_already_isnt_removed_again() -> None:
    assert (
        remove_unwanted(LIVE, {("dir", "a"), ("dir", "b")}, {("dir", "c")}, {"dir": DIRS}, RUN)
        == ()
    )


def want(name: str, node: NodePath = TEAMS) -> Wanted[Dir]:
    return Wanted(DIRS, Dir(name), node)


def test_the_node_alone_wanting_a_type_is_settled_once_it_plans_each_it_wants() -> None:
    mine = [want("a"), want("c")]
    assert node_settled("dir", TEAMS, mine, mine, {})


def test_the_node_alone_wanting_a_type_isnt_settled_while_held_or_above_one_held() -> None:
    mine = [want("a")]
    assert not node_settled("dir", TEAMS, mine, mine, {TEAMS: (Code.SCHEMA_INVALID,)})
    assert not node_settled("dir", TEAMS, mine, mine, {ACME: (Code.SCHEMA_INVALID,)})


def test_the_node_alone_wanting_a_type_isnt_settled_if_one_it_wants_isnt_planned() -> None:
    mine = [want("a"), want("c")]
    assert not node_settled("dir", TEAMS, mine, mine[:1], {})


def test_the_node_alone_wanting_a_type_isnt_settled_if_another_wants_one() -> None:
    wanted = [want("a"), want("c", ACME.child("other"))]
    assert not node_settled("dir", TEAMS, wanted, wanted, {})
