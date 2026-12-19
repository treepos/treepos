"""A team's access operation's precondition, against the teams' access to the repos."""

from treepos.github.team_access.model import TeamAccess
from treepos.github.team_access.operations import Change, Grant, Revoke
from treepos.github.team_access.precondition import unmet

LIVE = {"api/devs": TeamAccess("api", "devs", "write")}


def test_a_grant_needs_the_team_without_access_to_the_repo() -> None:
    assert unmet(Grant("api", "ops", "read"), LIVE) is None
    assert unmet(Grant("API", "devs", "read"), LIVE) == "team devs on API has access already"


def test_a_change_needs_the_role_its_plan_saw() -> None:
    assert unmet(Change("api", "devs", "read", expect={"role": "write"}), LIVE) is None
    assert unmet(Change("api", "devs", "read", expect={"role": "admin"}), LIVE) == (
        "team devs on api has the role write now, not admin"
    )


def test_a_revoke_needs_the_team_to_have_access_still() -> None:
    assert unmet(Revoke("api", "ops", expect={"role": "read"}), LIVE) == (
        "team ops on api has no access now"
    )
