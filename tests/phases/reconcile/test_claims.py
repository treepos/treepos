"""Claims: a GitHub object two objects in the tree want is an error on each, naming the other."""

from dataclasses import dataclass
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
    """A toy object: a directory, told apart by its name."""

    name: str


DIRS: ObjectType[Dir, Any] = toy_type("dir", lambda d: d.name, lambda desired, live: ())


def dir_(name: str, node: NodePath, *former: str) -> Wanted[Dir]:
    return Wanted(DIRS, Dir(name), node, former)


def test_one_address_wanted_twice_is_an_error_on_each_naming_the_other() -> None:
    found = claimed_twice([dir_("devs", ACME), dir_("devs", PLATFORM)])
    assert [(f.code, f.node, f.params["other"]) for f in found] == [
        (Code.NAME_CLAIMED_TWICE, ACME, "acme/platform"),
        (Code.NAME_CLAIMED_TWICE, PLATFORM, "acme"),
    ]


def test_a_former_name_two_objects_may_still_be_under_is_claimed_twice_too() -> None:
    found = claimed_twice([dir_("developers", ACME, "devs"), dir_("engineers", PLATFORM, "devs")])
    assert {f.params["address"] for f in found} == {"devs"}
    assert len(found) == 2


def test_a_former_name_written_twice_by_one_object_is_one_claim() -> None:
    assert claimed_twice([dir_("developers", ACME, "devs", "devs")]) == ()


def test_one_objects_name_is_its_own_not_a_claim_with_anothers_former_name() -> None:
    # the live object is paired with whoever has it as their own first, so it's not wanted twice
    assert claimed_twice([dir_("devs", ACME), dir_("developers", PLATFORM, "devs")]) == ()
