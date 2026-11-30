"""Claims: a GitHub object two objects in the tree want is an error on each, naming the other."""

from treepos.core.codes import Code
from treepos.core.paths import NodePath
from treepos.framework.tree import Wanted
from treepos.github.team.model import Team
from treepos.github.team.object_type import TEAM_TYPE
from treepos.phases.reconcile.claims import claimed_twice

ACME, PLATFORM = NodePath(("acme",)), NodePath(("acme", "platform"))


def team(name: str, node: NodePath, *former: str) -> Wanted[Team]:
    return Wanted(TEAM_TYPE, Team(name=name, privacy="closed"), node, former)


def test_one_address_wanted_twice_is_an_error_on_each_naming_the_other() -> None:
    found = claimed_twice([team("devs", ACME), team("devs", PLATFORM)])
    assert [(f.code, f.node, f.params["other"]) for f in found] == [
        (Code.NAME_CLAIMED_TWICE, ACME, "acme/platform"),
        (Code.NAME_CLAIMED_TWICE, PLATFORM, "acme"),
    ]


def test_a_former_name_two_objects_may_still_be_under_is_claimed_twice_too() -> None:
    found = claimed_twice([team("developers", ACME, "devs"), team("engineers", PLATFORM, "devs")])
    assert {f.params["address"] for f in found} == {"devs"}
    assert len(found) == 2


def test_a_former_name_written_twice_by_one_object_is_one_claim() -> None:
    assert claimed_twice([team("developers", ACME, "devs", "devs")]) == ()


def test_one_objects_name_is_its_own_not_a_claim_with_anothers_former_name() -> None:
    # the live team is paired with whoever has it as their own first, so it's not wanted twice
    assert claimed_twice([team("devs", ACME), team("developers", PLATFORM, "devs")]) == ()
