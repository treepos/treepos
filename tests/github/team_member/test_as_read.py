"""A live team member as the model has it: an org owner a plain member, anyone else as listed."""

import pytest

from treepos.github.team_member.as_read import as_read
from treepos.github.team_member.model import ROLES, Role, TeamMember


@pytest.mark.parametrize("role", ROLES)
def test_an_org_owner_is_a_plain_member_whatever_github_lists(role: Role) -> None:
    assert as_read(TeamMember("devs", 7, role, org_owner=True)) == TeamMember("devs", 7)


@pytest.mark.parametrize("role", ROLES)
def test_anyone_else_is_in_the_role_github_lists(role: Role) -> None:
    assert as_read(TeamMember("devs", 7, role)) == TeamMember("devs", 7, role)


def test_someone_pending_is_still_pending() -> None:
    assert as_read(TeamMember("devs", 7, pending=True)) == TeamMember("devs", 7, pending=True)
