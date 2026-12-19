"""A team's access's operations as the plan format writes them."""

import pytest

from treepos.github.team_access.describe import describe
from treepos.github.team_access.operations import Change, Grant, Revoke

TARGET = {"kind": "team_access", "org": "acme", "repo": "api", "team": "devs"}


def test_a_grant_is_an_add_expecting_no_access_and_setting_the_role() -> None:
    described = describe(Grant("api", "devs", "write"), "acme")
    assert (described.op, described.target, described.preconditions, described.changes) == (
        "add",
        TARGET,
        {"absent": True},
        {"role": "write"},
    )


def test_a_change_is_an_update_expecting_the_role_seen_and_setting_the_new_one() -> None:
    described = describe(Change("api", "devs", "read", expect={"role": "write"}), "acme")
    assert (described.op, described.target, described.preconditions, described.changes) == (
        "update",
        TARGET,
        {"role": "write"},
        {"role": "read"},
    )


def test_a_revoke_is_a_remove_expecting_the_role_seen() -> None:
    described = describe(Revoke("api", "devs", expect={"role": "admin"}), "acme")
    assert (described.op, described.target, described.preconditions, described.changes) == (
        "remove",
        TARGET,
        {"role": "admin"},
        {},
    )


def test_a_change_expecting_anything_but_a_role_is_a_bug_in_the_type() -> None:
    with pytest.raises(TypeError, match="role"):
        describe(Revoke("api", "devs", expect={"role": "read", "id": 3}), "acme")
