"""`organization` 0.1: the org's own settings, its break-glass owners, and its teams."""

from typing import Any

import pytest
from pydantic import ValidationError
from tests.support.walk import built, written

from treepos.core.paths import NodePath
from treepos.kinds.organization.spec import OrganizationSpec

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
    claims = ("repository_owner_id", "repository_id", "context")
    assert github.actions.oidc.include_claim_keys == claims
    assert (settings.untracked, settings.hand_grants, settings.suspended) == ("warn", "revert", ())
    assert (settings.max_members, settings.teams) == (None, ())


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
        ({"github": {"base_permission": "write"}}, "'none' or 'read'"),
        ({"github": {"actions": {"oidc": {"include_claim_keys": ["a", "a"]}}}}, "written twice"),
        ({"untracked": "ignore"}, "'allow' or 'warn'"),
        ({"hand_grants": "keep"}, "'revert' or 'report'"),
        ({"hand_grants": "report"}, "report isn't built yet"),
        ({"suspended": [0]}, "greater than or equal to 1"),
        ({"max_members": 0}, "greater than or equal to 1"),
    ],
    ids=[
        "login",
        "base permission",
        "claim keys",
        "untracked",
        "hand grants",
        "hand grants reported, not built yet",
        "suspended",
        "seats",
    ],
)
def test_a_setting_outside_its_values_is_refused(fields: dict[str, Any], problem: str) -> None:
    with pytest.raises(ValidationError, match=problem):
        spec(**fields)


@pytest.mark.unverified
@pytest.mark.parametrize("login", ["acme", "Acme-Corp", "org2"])
def test_a_login_is_letters_digits_and_hyphens(login: str) -> None:
    assert spec(github={"login": login}).github.login == login


def test_an_org_is_the_top_node_and_its_teams_are_its_content() -> None:
    top, findings = built(org(teams=[written("team", "devs", github={"name": "devs"})]))
    assert findings == []
    assert top is not None
    assert top.node == NodePath(("acme",))
    [devs] = top.children
    assert (devs.built.placed.handle, devs.built.node) == ("devs", NodePath(("acme",)))


def test_its_teams_hold_teams_and_nothing_else() -> None:
    _, findings = built(org(teams=[written("member_source/list")]))
    assert findings == ["spec.teams[0]: this field holds team, not member_source/list"]


@pytest.mark.parametrize(
    ("fields", "at"),
    [
        ({"repositories": []}, "spec.repositories"),
        ({"github": {"login": "acme", "owners": ["will"], "roles": []}}, "spec.github.roles"),
        (
            {"github": {"login": "acme", "owners": ["will"], "variables": []}},
            "spec.github.variables",
        ),
    ],
    ids=["repositories", "roles", "variables"],
)
def test_what_isnt_built_yet_is_refused_as_unknown(fields: dict[str, Any], at: str) -> None:
    _, findings = built(org(**fields))
    assert findings == [f"{at}: isn't a field of organization 0.1"]
