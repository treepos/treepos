"""Claims: a GitHub object two objects in the tree want is an error on each but the one that keeps
it: one that has its own already, or else the one in a node above the others'."""

from dataclasses import dataclass, replace
from typing import Any

import pytest
from tests.support.toy_type import toy_type

from treepos.core.codes import Code
from treepos.core.paths import NodePath
from treepos.framework.object_type import ObjectType
from treepos.framework.tree import Wanted
from treepos.phases.reconcile.claims import claimed_twice

ACME, PLATFORM = NodePath(("acme",)), NodePath(("acme", "platform"))
DATA, DOCS = PLATFORM.child("data"), ACME.child("docs")
UNNAMED = "can't be claimed here: another claims it"


@dataclass(frozen=True)
class Dir:
    """A toy object: a directory, told apart by its mark, or else its name."""

    name: str
    mark: str | None = None


DIRS: ObjectType[Dir, Any] = toy_type(
    "dir", lambda d: d.mark or d.name, lambda desired, live: (), unowned=lambda d: d.name
)
NONE: dict[str, dict[str, Dir]] = {"dir": {}}


def dir_(name: str, node: NodePath, *former: str, mark: str | None = None) -> Wanted[Dir]:
    return Wanted(DIRS, Dir(name, mark), node, former)


def test_one_address_wanted_by_two_siblings_is_an_error_on_each_naming_the_other() -> None:
    found = claimed_twice([dir_("devs", DOCS), dir_("devs", PLATFORM)], NONE)
    assert [(f.code, f.node, f.params["problem"]) for f in found] == [
        (Code.NAME_CLAIMED_TWICE, DOCS, "is claimed here and by acme/platform: one must go"),
        (Code.NAME_CLAIMED_TWICE, PLATFORM, "is claimed here and by acme/docs: one must go"),
    ]


def test_one_node_wanting_one_address_twice_is_an_error_on_each() -> None:
    found = claimed_twice([dir_("devs", ACME), dir_("devs", ACME)], NONE)
    assert [f.node for f in found] == [ACME, ACME]


@pytest.mark.parametrize("nodes", [(ACME, DATA, DOCS), (DATA, DOCS, ACME)])
def test_the_object_in_a_node_above_every_other_keeps_the_address(
    nodes: tuple[NodePath, ...],
) -> None:
    found = claimed_twice([dir_("devs", node) for node in nodes], NONE)
    assert [(f.node, f.params["problem"]) for f in found] == [(DATA, UNNAMED), (DOCS, UNNAMED)]


def test_nobody_keeps_an_address_where_no_node_is_above_every_other() -> None:
    found = claimed_twice([dir_("devs", node) for node in (PLATFORM, DATA, DOCS)], NONE)
    assert [(f.node, f.params["problem"]) for f in found] == [
        (PLATFORM, "is claimed here and by acme/platform/data, acme/docs: one must go"),
        (DATA, UNNAMED),
        (DOCS, "is claimed here and by acme/platform, acme/platform/data: one must go"),
    ]


def test_the_higher_object_keeps_a_former_name_too() -> None:
    wanted = [dir_("engineers", PLATFORM, "devs"), dir_("developers", ACME, "devs")]
    [found] = claimed_twice(wanted, NONE)
    assert (found.node, found.params["address"]) == (PLATFORM, "devs")


def test_a_former_name_two_objects_may_still_be_under_is_claimed_twice_too() -> None:
    wanted = [dir_("developers", DOCS, "devs"), dir_("engineers", PLATFORM, "devs")]
    found = claimed_twice(wanted, NONE)
    assert {f.params["address"] for f in found} == {"devs"}
    assert len(found) == 2


def test_a_former_name_written_twice_by_one_object_is_one_claim() -> None:
    assert claimed_twice([dir_("developers", ACME, "devs", "devs")], NONE) == ()


def test_one_objects_name_is_its_own_not_a_claim_with_anothers_former_name() -> None:
    # the live object is paired with whoever has it as their own first, so it's not wanted twice
    assert claimed_twice([dir_("devs", ACME), dir_("developers", PLATFORM, "devs")], NONE) == ()


def test_the_object_whose_own_is_live_under_the_name_keeps_it_and_the_newcomer_is_the_error() -> (
    None
):
    wanted = [dir_("web", ACME, "web", mark="a"), dir_("web", PLATFORM, "web", mark="b")]
    [found] = claimed_twice(wanted, {"dir": {"a": Dir("web", "a")}})
    assert found.node == PLATFORM


def test_the_object_whose_own_is_live_under_the_name_keeps_it_from_a_node_above() -> None:
    wanted = [dir_("web", ACME, "web", mark="a"), dir_("web", PLATFORM, "web", mark="b")]
    [found] = claimed_twice(wanted, {"dir": {"b": Dir("web", "b")}})
    assert found.node == ACME
    assert found.params["problem"] == "is claimed here and by acme/platform: one must go"


def test_two_newcomers_are_both_errors_beside_the_one_that_keeps_it() -> None:
    wanted = [dir_("web", ACME, "web", mark=mark) for mark in ("a", "b", "c")]
    found = claimed_twice(wanted, {"dir": {"b": Dir("web", "b")}})
    assert [f.params["problem"] for f in found] == [
        "is claimed here and by acme, acme: one must go"
    ] * 2


def test_an_object_renaming_its_own_claims_the_name_it_wants_as_a_newcomer_does() -> None:
    wanted = [dir_("web", DOCS, "web", "old", mark="a"), dir_("web", PLATFORM, "web", mark="b")]
    found = claimed_twice(wanted, {"dir": {"a": Dir("old", "a")}})
    assert [(f.node, f.params["address"]) for f in found] == [(DOCS, "web"), (PLATFORM, "web")]


def test_an_object_renaming_its_own_keeps_the_name_its_own_still_has() -> None:
    wanted = [dir_("web", ACME, "web", "old", mark="a"), dir_("old", PLATFORM, "old", mark="b")]
    [found] = claimed_twice(wanted, {"dir": {"a": Dir("old", "a")}})
    assert (found.node, found.params["address"]) == (PLATFORM, "old")


def test_an_object_whose_own_is_renamed_already_no_longer_claims_its_former_name() -> None:
    wanted = [dir_("web", ACME, "web", "old", mark="a"), dir_("old", PLATFORM, "old", mark="b")]
    assert claimed_twice(wanted, {"dir": {"a": Dir("web", "a")}}) == ()


def test_a_type_without_unowned_addresses_has_nobody_keeping_a_name() -> None:
    plain = replace(DIRS, unowned=None)
    wanted = [
        replace(dir_("devs", DOCS, "old"), type=plain),
        replace(dir_("ops", PLATFORM, "old"), type=plain),
    ]
    assert len(claimed_twice(wanted, {"dir": {"devs": Dir("devs"), "old": Dir("old")}})) == 2


def test_a_type_that_couldnt_be_read_has_nobody_keeping_a_name() -> None:
    wanted = [dir_("web", DOCS, "web", mark="a"), dir_("web", PLATFORM, "web", mark="b")]
    assert len(claimed_twice(wanted, {})) == 2
