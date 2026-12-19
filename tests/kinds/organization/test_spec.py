"""`organization`: the org's own settings, its break-glass owners, and its teams."""

from typing import Any

import pytest
from pydantic import ValidationError
from tests.support.stub_kinds import kinds
from tests.support.walk import built, built_codes, built_ok, written

from treepos.core.codes import Code
from treepos.core.paths import NodePath
from treepos.kinds.organization import ORGANIZATION
from treepos.kinds.organization.spec import OrganizationSpec

KINDS = kinds(ORGANIZATION)

REQUIRED: dict[str, Any] = {
    "github": {"login": "acme", "owners": ["will"]},
    "break_glass": ["will"],
}


def spec(**fields: Any) -> OrganizationSpec:
    github = REQUIRED["github"] | fields.pop("github", {})
    return OrganizationSpec.model_validate(REQUIRED | {"github": github} | fields)


def org(**fields: Any) -> dict[str, Any]:
    return written("organization", "acme", **(REQUIRED | fields))


def test_what_it_leaves_out_defaults_as_the_design_says() -> None:
    settings = spec()
    github = settings.github
    assert (github.members, github.exclude_members, github.base_permission) == ((), (), "none")
    assert github.members_can_create_repositories is False
    assert (settings.suspended, settings.teams) == ((), ())


@pytest.mark.parametrize(
    "fields",
    [{"break_glass": ["will"]}, {"github": {"login": "acme", "owners": ["will"]}}],
    ids=["no github.login", "no break_glass"],
)
def test_a_login_and_a_break_glass_owner_are_required(fields: dict[str, Any]) -> None:
    with pytest.raises(ValidationError, match="Field required"):
        OrganizationSpec.model_validate(fields)


def test_every_break_glass_owner_is_an_owner() -> None:
    with pytest.raises(
        ValidationError, match=r"'bob' is break-glass, so must be in github\.owners"
    ):
        spec(break_glass=["will", "bob"])


def test_an_org_has_at_least_one_break_glass_owner() -> None:
    with pytest.raises(ValidationError, match="at least one"):
        spec(break_glass=[])


@pytest.mark.parametrize(
    ("fields", "problem"),
    [
        ({"github": {"login": "a b"}}, "isn't a GitHub login"),
        ({"github": {"base_permission": "maintain"}}, "'none', 'read', 'write' or 'admin'"),
        ({"suspended": [0]}, "greater than or equal to 1"),
    ],
    ids=["login", "base permission", "suspended"],
)
def test_a_setting_outside_its_values_is_refused(fields: dict[str, Any], problem: str) -> None:
    with pytest.raises(ValidationError, match=problem):
        spec(**fields)


@pytest.mark.parametrize("permission", ["none", "read", "write", "admin"])
def test_any_base_permission_github_has_is_written(permission: str) -> None:
    assert spec(github={"base_permission": permission}).github.base_permission == permission


def test_an_org_is_the_top_node_and_its_teams_are_its_content() -> None:
    top = built_ok(org(teams=[written("team", "devs")]), KINDS)
    assert top.node == NodePath(("acme",))
    [devs] = top.children
    assert (devs.built.placed.handle, devs.built.node) == ("devs", NodePath(("acme",)))


def test_its_teams_hold_teams_and_nothing_else() -> None:
    assert built_codes(org(teams=[written("member_source/list")]), KINDS) == [
        ("spec.teams[0]", Code.SCHEMA_INVALID)
    ]


@pytest.mark.parametrize(
    ("fields", "at"),
    [
        ({"github": {"login": "acme", "owners": ["will"], "roles": []}}, "spec.github.roles"),
        (
            {"github": {"login": "acme", "owners": ["will"], "variables": []}},
            "spec.github.variables",
        ),
        (
            {"github": {"login": "acme", "owners": ["will"], "actions": {}}},
            "spec.github.actions",
        ),
        ({"untracked": "warn"}, "spec.untracked"),
        ({"hand_grants": "revert"}, "spec.hand_grants"),
        ({"max_members": 50}, "spec.max_members"),
    ],
    ids=["roles", "variables", "actions", "untracked", "hand grants", "max members"],
)
def test_what_isnt_built_yet_is_refused_as_unknown(fields: dict[str, Any], at: str) -> None:
    assert built_codes(org(**fields), KINDS) == [(at, Code.UNKNOWN_FIELD)]


def test_a_member_written_again_is_read_once_with_a_warning_where_it_is() -> None:
    twice = {"login": "acme", "owners": ["will"], "members": ["will", "will"]}
    top, found = built(org(github=twice), KINDS)
    assert top is not None
    assert top.placed.spec.github.members == ("will",)
    assert found == ["spec.github.members: 'will' written again in this list, so each is read once"]
