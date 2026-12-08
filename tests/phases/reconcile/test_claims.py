"""Claims: a GitHub object two objects in the tree want is an error on each, naming the other, but
for one that has its own already, which keeps it."""

from dataclasses import dataclass, replace
from typing import Any

from tests.support.toy_type import toy_type

from treepos.core.codes import Code
from treepos.core.paths import NodePath
from treepos.framework.object_type import ObjectType
from treepos.framework.tree import Wanted
from treepos.phases.reconcile.claims import claimed_twice

ACME, PLATFORM = NodePath(("acme",)), NodePath(("acme", "platform"))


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


def test_one_address_wanted_twice_is_an_error_on_each_naming_the_other() -> None:
    found = claimed_twice([dir_("devs", ACME), dir_("devs", PLATFORM)], NONE)
    assert [(f.code, f.node, f.params["other"]) for f in found] == [
        (Code.NAME_CLAIMED_TWICE, ACME, "acme/platform"),
        (Code.NAME_CLAIMED_TWICE, PLATFORM, "acme"),
    ]


def test_a_former_name_two_objects_may_still_be_under_is_claimed_twice_too() -> None:
    wanted = [dir_("developers", ACME, "devs"), dir_("engineers", PLATFORM, "devs")]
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
    assert (found.node, found.params["other"]) == (PLATFORM, "acme")


def test_two_newcomers_are_both_errors_beside_the_one_that_keeps_it() -> None:
    wanted = [dir_("web", ACME, "web", mark=mark) for mark in ("a", "b", "c")]
    found = claimed_twice(wanted, {"dir": {"b": Dir("web", "b")}})
    assert [f.params["other"] for f in found] == ["acme, acme", "acme, acme"]


def test_an_object_renaming_its_own_claims_the_name_it_wants_as_a_newcomer_does() -> None:
    wanted = [dir_("web", ACME, "web", "old", mark="a"), dir_("web", PLATFORM, "web", mark="b")]
    found = claimed_twice(wanted, {"dir": {"a": Dir("old", "a")}})
    assert [(f.node, f.params["address"]) for f in found] == [(ACME, "web"), (PLATFORM, "web")]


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
        replace(dir_("devs", ACME, "old"), type=plain),
        replace(dir_("ops", PLATFORM, "old"), type=plain),
    ]
    assert len(claimed_twice(wanted, {"dir": {"devs": Dir("devs"), "old": Dir("old")}})) == 2


def test_a_type_that_couldnt_be_read_has_nobody_keeping_a_name() -> None:
    wanted = [dir_("web", ACME, "web", mark="a"), dir_("web", PLATFORM, "web", mark="b")]
    assert len(claimed_twice(wanted, {})) == 2
