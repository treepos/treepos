"""The teams and policies a test writes: each builds, and is as the test names it."""

from tests.support.org import organization
from tests.support.people import people
from tests.support.trees import DELEGATION, member_list, policy, team
from tests.support.walk import built_ok
from treepos.phases.compile.bounds import check_bounds


def org(*teams: dict[str, object]) -> dict[str, object]:
    return organization(github={"members": ["will"]}, people=people(), teams=list(teams))


def test_a_team_is_handled_by_its_name_lowercased_with_hyphens_for_spaces() -> None:
    written = team("Platform Devs", privacy="closed")
    assert (written["handle"], written["spec"]["github"]) == (
        "platform-devs",
        {"name": "Platform Devs", "privacy": "closed"},
    )
    built_ok(org(written))


def test_a_team_given_members_lists_them_and_one_given_none_has_no_list() -> None:
    assert team("devs", "will", "ally")["spec"]["github"]["members"] == member_list(
        ["will", "ally"]
    )
    assert "members" not in team("devs")["spec"]["github"]
    built_ok(org(team("devs", "will")))


def test_the_names_a_team_had_are_its_previously_beside_its_github_settings() -> None:
    assert team("devs", previously=["old"])["spec"]["previously"] == ["old"]
    assert "previously" not in team("devs")["spec"]


def test_a_member_list_names_its_exclusions() -> None:
    assert member_list(["will"])["spec"] == {"members": ["will"], "exclude": []}
    assert member_list(["will"], ["bob"])["spec"]["exclude"] == ["bob"]


def test_a_policy_wraps_its_child_with_its_rules() -> None:
    wrapped = policy("p", team("devs"), DELEGATION)
    assert (wrapped["spec"]["rules"], wrapped["spec"]["child"]["handle"]) == ([DELEGATION], "devs")


def test_the_delegation_rule_lets_one_policy_be_written_below_another() -> None:
    teams = {"handle": "teams", "match": {"kind": "team"}, "writable": ["*"]}
    outer = policy("outer", policy("inner", team("devs"), teams), teams, DELEGATION)
    assert check_bounds(built_ok(org(outer))) == ()
