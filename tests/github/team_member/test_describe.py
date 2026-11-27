"""A team member's operations as the plan format writes them."""

import pytest

from treepos.github.team_member.describe import describe
from treepos.github.team_member.operations import Add, Demote, Remove

TARGET = {"kind": "team_member", "org": "acme", "team": "devs", "account_id": 7}


def test_adding_someone_is_add_team_member_expecting_them_absent() -> None:
    described = describe(Add("devs", 7), "acme")
    assert (described.op, described.target, described.preconditions, described.changes) == (
        "add",
        TARGET,
        {"absent": True},
        {},
    )


def test_making_a_maintainer_a_plain_member_is_an_update_setting_the_role() -> None:
    described = describe(Demote("devs", 7, expect={"role": "maintainer"}), "acme")
    assert (described.op, described.target, described.preconditions, described.changes) == (
        "update",
        TARGET,
        {"role": "maintainer"},
        {"role": "member"},
    )


def test_a_removal_is_remove_team_member_expecting_them_as_seen() -> None:
    described = describe(Remove("devs", 7, expect={"role": "member"}), "acme")
    assert (described.op, described.target, described.preconditions) == (
        "remove",
        TARGET,
        {"role": "member"},
    )


def test_a_change_expecting_anything_but_a_role_is_a_bug_in_the_type() -> None:
    with pytest.raises(TypeError, match="role"):
        describe(Remove("devs", 7, expect={"role": "member", "id": 3}), "acme")
