"""A team's access's diff: granted when absent, its role changed when it holds another."""

from treepos.github.team_access.diff import diff
from treepos.github.team_access.model import TeamAccess
from treepos.github.team_access.operations import Change, Grant

WRITE = TeamAccess("api", "devs", "write")


def test_a_team_with_no_access_is_granted_its_role() -> None:
    assert diff(WRITE, None) == (Grant("api", "devs", "write"),)


def test_a_team_holding_its_role_needs_nothing() -> None:
    assert diff(WRITE, WRITE) == ()


def test_a_team_holding_another_role_has_it_changed_expecting_the_one_seen() -> None:
    live = TeamAccess("API", "devs", "admin")
    assert diff(WRITE, live) == (Change("API", "devs", "write", expect={"role": "admin"}),)
