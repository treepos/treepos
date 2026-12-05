"""The organization a test writes: one that builds, with only what the test adds."""

from tests.support.org import organization
from tests.support.walk import built


def test_the_org_a_test_writes_builds_with_no_findings() -> None:
    tree, findings = built(organization())
    assert (tree is not None, findings) == (True, [])


def test_what_a_test_gives_is_added_and_its_github_settings_merged() -> None:
    org = organization(github={"base_permission": "read"}, teams=[])
    assert org["spec"]["github"] == {
        "login": "acme",
        "owners": ["will"],
        "base_permission": "read",
    }
    assert (org["spec"]["break_glass"], org["spec"]["teams"]) == (["will"], [])
