"""Claims: a GitHub object two objects in the tree want is an error on each but the one that keeps
it: the one whose own it is, or else the one in a node above the others'."""

from dataclasses import dataclass
from typing import Any

import pytest
from tests.support.toy_type import toy_type

from treepos.core.codes import Code
from treepos.core.paths import NodePath
from treepos.framework.object_type import ObjectType
from treepos.framework.tree import Own, Wanted
from treepos.phases.reconcile.claims import claimed_twice

ACME, PLATFORM = NodePath(("acme",)), NodePath(("acme", "platform"))
DATA, DOCS = PLATFORM.child("data"), ACME.child("docs")
UNNAMED = "can't be claimed here: another claims it"


@dataclass(frozen=True)
class Dir:
    """A toy object: a directory, told apart by its name."""

    name: str


DIRS: ObjectType[Dir, Any] = toy_type("dir", lambda d: d.name, lambda desired, live: ())


def dir_(
    name: str, node: NodePath, *former: str, own: str | None = None, sure: bool = True
) -> Wanted[Dir]:
    return Wanted(DIRS, Dir(name), node, former, own=None if own is None else Own(own, sure))


def claimed(wanted: list[Wanted[Dir]], *live: str) -> list[tuple[NodePath, str]]:
    """The node and the address of each error, where the dirs named `live` are."""
    found = claimed_twice(wanted, {"dir": {name: Dir(name) for name in live}})
    assert all(f.code is Code.NAME_CLAIMED_TWICE for f in found)
    return [(f.node, f.params["address"]) for f in found]


def problems(wanted: list[Wanted[Dir]]) -> list[tuple[NodePath, str]]:
    return [(f.node, f.params["problem"]) for f in claimed_twice(wanted, {"dir": {}})]


# --- what nobody owns -------------------------------------------------------------------------


def test_one_address_wanted_by_two_siblings_is_an_error_on_each_naming_the_other() -> None:
    assert problems([dir_("devs", DOCS), dir_("devs", PLATFORM)]) == [
        (DOCS, "is claimed here and by acme/platform: one must go"),
        (PLATFORM, "is claimed here and by acme/docs: one must go"),
    ]


def test_one_node_wanting_one_address_twice_is_an_error_on_each_saying_both_are_here() -> None:
    here = "is claimed by more than one entry here, as its name or one it still has: one must go"
    assert problems([dir_("devs", ACME), dir_("devs", ACME)]) == [(ACME, here), (ACME, here)]


@pytest.mark.parametrize("nodes", [(ACME, DATA, DOCS), (DATA, DOCS, ACME)])
def test_the_object_in_a_node_above_every_other_keeps_the_address(
    nodes: tuple[NodePath, ...],
) -> None:
    assert problems([dir_("devs", node) for node in nodes]) == [(DATA, UNNAMED), (DOCS, UNNAMED)]


def test_nobody_keeps_an_address_where_no_node_is_above_every_other() -> None:
    assert problems([dir_("devs", node) for node in (PLATFORM, DATA, DOCS)]) == [
        (PLATFORM, "is claimed here and by acme/platform/data, acme/docs: one must go"),
        (DATA, UNNAMED),
        (DOCS, "is claimed here and by acme/platform, acme/platform/data: one must go"),
    ]


# --- a former name ----------------------------------------------------------------------------


def test_the_higher_object_keeps_a_live_one_two_list_as_a_former_name() -> None:
    wanted = [dir_("engineers", PLATFORM, "devs"), dir_("developers", ACME, "devs")]
    assert claimed(wanted, "devs") == [(PLATFORM, "devs")]


def test_a_live_one_two_siblings_list_as_a_former_name_is_an_error_on_each() -> None:
    wanted = [dir_("developers", DOCS, "devs"), dir_("engineers", PLATFORM, "devs")]
    assert claimed(wanted, "devs") == [(DOCS, "devs"), (PLATFORM, "devs")]


def test_an_object_that_wants_a_name_keeps_it_from_one_above_that_only_had_it() -> None:
    wanted = [dir_("devs", PLATFORM), dir_("developers", ACME, "devs")]
    assert claimed(wanted, "devs") == [(ACME, "devs")]


@pytest.mark.parametrize(
    "live", [(), ("devs", "developers")], ids=["nothing is live under it", "its own name is live"]
)
def test_a_former_name_that_would_take_nothing_claims_nothing(live: tuple[str, ...]) -> None:
    assert claimed([dir_("devs", PLATFORM), dir_("developers", ACME, "devs")], *live) == []


def test_a_former_name_written_twice_by_one_object_is_one_claim() -> None:
    assert claimed([dir_("developers", ACME, "devs", "devs")], "devs") == []


# --- what's an object's own -------------------------------------------------------------------


@pytest.mark.parametrize(("owner", "newcomer"), [(ACME, PLATFORM), (PLATFORM, ACME)])
def test_the_object_whose_own_it_is_keeps_it_from_any_node(
    owner: NodePath, newcomer: NodePath
) -> None:
    wanted = [dir_("web", owner, own="web"), dir_("web", newcomer)]
    assert claimed(wanted, "web") == [(newcomer, "web")]


def test_two_newcomers_are_both_errors_beside_the_one_whose_own_it_is() -> None:
    wanted = [dir_("web", DATA), dir_("web", PLATFORM, own="web"), dir_("site", DOCS, "web")]
    assert claimed(wanted, "web") == [(DATA, "web"), (DOCS, "web")]


def test_an_object_renaming_its_own_keeps_the_name_it_still_has() -> None:
    wanted = [dir_("web", ACME, "old", own="old"), dir_("old", PLATFORM)]
    assert claimed(wanted, "old") == [(PLATFORM, "old")]


def test_an_object_renaming_its_own_claims_the_name_it_wants_as_a_newcomer_does() -> None:
    wanted = [dir_("web", DOCS, "old", own="old"), dir_("web", PLATFORM)]
    assert claimed(wanted, "old") == [(DOCS, "web"), (PLATFORM, "web")]


def test_one_whose_own_has_a_name_it_doesnt_list_claims_that_name_and_the_one_it_wants() -> None:
    wanted = [dir_("new", PLATFORM, own="web"), dir_("web", DOCS), dir_("new", DATA)]
    assert claimed(wanted, "web") == [(DATA, "new"), (DOCS, "web")]


def test_what_an_object_isnt_sure_is_its_own_is_claimed_as_a_name_is() -> None:
    wanted = [dir_("new", DATA, own="web", sure=False), dir_("web", DOCS)]
    assert claimed(wanted, "web") == [(DATA, "web"), (DOCS, "web")]


def test_one_whose_own_it_surely_is_keeps_it_from_one_that_isnt_sure() -> None:
    wanted = [dir_("web", DATA, own="web", sure=False), dir_("web", DOCS, own="web")]
    assert claimed(wanted, "web") == [(DATA, "web")]


def test_a_type_that_couldnt_be_read_has_nobody_owning_a_name() -> None:
    assert len(claimed_twice([dir_("web", DOCS), dir_("web", PLATFORM)], {})) == 2
