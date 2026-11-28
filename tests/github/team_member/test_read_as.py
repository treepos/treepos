"""The role a team member is read as: an owner always a plain member, anyone else as GitHub says."""

import pytest

from treepos.github.team_member.model import ROLES, Role
from treepos.github.team_member.read_as import read_as


@pytest.mark.parametrize("role", ROLES)
def test_an_owner_is_read_as_a_plain_member_whatever_github_lists(role: Role) -> None:
    assert read_as(role, owner=True) == "member"


@pytest.mark.parametrize("role", ROLES)
def test_anyone_else_is_read_in_the_role_github_lists(role: Role) -> None:
    assert read_as(role, owner=False) == role
