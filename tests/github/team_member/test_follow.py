"""A live team member as GitHub will have it once the plan's renames have run."""

from treepos.github.team_member.follow import follow
from treepos.github.team_member.model import TeamMember

ALICE = TeamMember("devs", 7)


def test_a_member_follows_their_team_renamed() -> None:
    renames = {"team": {"devs": "developers"}}
    assert follow(ALICE, renames) == TeamMember("developers", 7)
    assert follow(TeamMember("ops", 8), renames) == TeamMember("ops", 8)
