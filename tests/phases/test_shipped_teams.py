"""The teams the phases tests build: closed and top-level unless a test gives otherwise."""

from tests.phases.shipped_teams import team, wanted_team

from treepos.core.paths import NodePath
from treepos.github.team.model import Team
from treepos.github.team.object_type import TEAM_TYPE

ACME = NodePath(("acme",))


def test_a_team_is_closed_and_top_level_unless_given() -> None:
    assert team("eng") == Team(name="eng", privacy="closed", parent=None, id=None)
    assert team("devs", privacy="secret", parent="eng", id=2) == Team(
        name="devs", privacy="secret", parent="eng", id=2
    )


def test_a_wanted_team_is_that_team_in_its_node_with_the_addresses_it_may_still_be_under() -> None:
    wanted = wanted_team("developers", ACME, parent="eng", former=("devs",))
    assert (wanted.type, wanted.model, wanted.node, wanted.former) == (
        TEAM_TYPE,
        team("developers", parent="eng"),
        ACME,
        ("devs",),
    )
