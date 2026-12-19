"""How a team's access's operations sit in a plan, and what they're within."""

from tests.support.repo import RUN

from treepos.github.team_access.model import TeamAccess
from treepos.github.team_access.operations import Change, Grant, Revoke
from treepos.github.team_access.order import needs, remove, within

BOTH = (("repository", "api"), ("team", "devs"))


def test_a_grant_or_change_needs_its_repo_and_its_team() -> None:
    assert needs(Grant("API", "devs", "write")) == BOTH
    assert needs(Change("API", "devs", "read", expect={"role": "write"})) == BOTH


def test_a_revoke_needs_them_where_the_plan_wants_them_too() -> None:
    assert needs(Revoke("API", "devs", expect={"role": "write"})) == BOTH


def test_it_is_within_its_repo_and_its_team() -> None:
    assert within(TeamAccess("API", "devs", "write")) == BOTH


def test_each_grant_nobody_declares_is_revoked_expecting_its_role() -> None:
    live = (TeamAccess("api", "devs", "write"), TeamAccess("web", "ops", "admin"))
    assert remove(live, RUN) == (
        Revoke("api", "devs", expect={"role": "write"}),
        Revoke("web", "ops", expect={"role": "admin"}),
    )
