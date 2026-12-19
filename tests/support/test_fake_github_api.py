"""The fake GitHub client: what it adds to the in-memory GitHub (its knobs, and the shapes it owns
as GitHub's REST API shows them) and that it leaves GitHub's rules to the in-memory GitHub."""

from collections.abc import Callable, Iterable
from dataclasses import replace
from typing import Literal

import pytest

from tests.support.api_errors import bad_gateway, forbidden
from tests.support.fake_github_api.facade import FakeGitHubApi
from tests.support.github_data import repo_data, string_properties, team_data
from tests.support.repo import VALUES, repo
from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.api.people import InvitationData
from treepos.adapters.github_api.api.repos import RepoData
from treepos.adapters.github_api.api.team_access import RepoTeamData
from treepos.adapters.github_api.api.team_members import TeamMemberData
from treepos.core.json import JSON
from treepos.github.mark_properties.model import Definition
from treepos.github.org_member.model import OrgMember
from treepos.github.organization.provider import PRIVATE, PROFILE
from treepos.github.organization.settings import CREATES_PRIVATE, CREATES_PUBLIC, CREATING
from treepos.github.repository.model import Repo
from treepos.github.repository.provider import ProviderSettings
from treepos.github.team.model import Team
from treepos.github.team_member.model import TeamMember

ORG = "acme"
OWNER, ALICE, BOB = OrgMember(1, "owner"), OrgMember(2, "member"), OrgMember(3, "member")
ENG, DEVS = Team("Eng", "closed"), Team("devs", "closed", "eng")
BODY: dict[str, JSON] = {
    "name": "main",
    "target": "branch",
    "enforcement": "active",
    "bypass_actors": [],
    "conditions": {"ref_name": {"include": ["refs/heads/main"], "exclude": []}},
    "rules": [
        {"type": "deletion"},
        {"type": "pull_request", "parameters": {"required_approving_review_count": 1}},
    ],
}
GIVEN = (
    Definition("team", "string"),
    Definition("tier", "single_select", ("a", "b"), values_editable_by="org_and_repo_actors"),
)


def fake(
    *,
    teams: Iterable[Team] = (),
    members: Iterable[OrgMember] = (),
    in_teams: Iterable[TeamMember] = (),
    repos: Iterable[Repo] = (),
    defined: Iterable[str] = (),
) -> FakeGitHubApi:
    """The org `acme` holding exactly these, and defining these custom properties."""
    api = FakeGitHubApi(ORG)
    api.shared.github.seed_teams(ORG, teams)
    api.shared.github.seed_members(ORG, members)
    api.shared.github.seed_team_members(ORG, in_teams)
    api.shared.github.seed_repos(ORG, repos)
    api.shared.github.properties(ORG).update(string_properties(*defined))
    return api


def status_of(call: Callable[[], object]) -> int | None:
    """The status GitHub answers the call with, which must fail."""
    with pytest.raises(ApiError) as failed:
        call()
    return failed.value.status


# --- a call that must fail --------------------------------------------------------------------


def test_with_no_calls_named_a_failure_fails_every_call() -> None:
    api = fake()
    api.shared.fail(bad_gateway())
    assert [status_of(lambda: api.teams(ORG)), status_of(lambda: api.repos(ORG))] == [502, 502]


def test_a_failure_fails_only_the_calls_it_names() -> None:
    api = fake()
    api.shared.fail(bad_gateway(), on=["repos"])
    assert api.teams(ORG) == []
    assert status_of(lambda: api.repos(ORG)) == 502


def test_a_failure_for_some_times_fails_that_many_calls_then_the_calls_succeed() -> None:
    api = fake()
    api.shared.fail(bad_gateway(), times=2)
    failed = [status_of(lambda: api.teams(ORG)), status_of(lambda: api.teams(ORG))]
    assert (failed, api.teams(ORG)) == ([502, 502], [])


def test_a_failure_counts_only_the_calls_it_names() -> None:
    api = fake()
    api.shared.fail(bad_gateway(), on=["repos"], times=1)
    assert api.teams(ORG) == []  # not counted
    assert status_of(lambda: api.repos(ORG)) == 502
    assert api.repos(ORG) == []


def test_a_call_that_fails_is_logged_all_the_same() -> None:
    api = fake()
    api.shared.fail(forbidden())
    status_of(lambda: api.teams(ORG))
    assert api.shared.calls == [("teams", ORG)]


def test_a_write_that_fails_changes_nothing() -> None:
    api = fake()
    api.shared.fail(bad_gateway(), on=["create_repo"])
    status_of(lambda: api.create_repo(ORG, name="api", visibility="private", properties={}))
    assert api.shared.github.repos(ORG) == {}


# --- what a test says GitHub holds ------------------------------------------------------------


def test_a_team_github_gave_another_slug_is_listed_with_it() -> None:
    api = fake(teams=[Team("Engineering", "closed")])
    api.shared.reslug(ORG, "engineering", "engineering-1")
    assert [each.slug for each in api.teams(ORG)] == ["engineering-1"]


def test_a_team_github_gave_another_slug_is_known_only_by_it() -> None:
    api = fake(teams=[Team("Engineering", "closed")])
    api.shared.reslug(ORG, "engineering", "engineering-1")
    assert api.team_members(ORG, "engineering-1") == []
    assert status_of(lambda: api.team_members(ORG, "engineering")) == 404


def test_a_renamed_team_has_the_slug_of_its_new_name_again() -> None:
    api = fake(teams=[Team("Engineering", "closed")])
    api.shared.reslug(ORG, "engineering", "engineering-1")
    api.update_team(ORG, "engineering-1", {"name": "Platform"})
    assert [each.slug for each in api.teams(ORG)] == ["platform"]


def test_a_team_is_listed_with_the_fields_a_test_says_instead() -> None:
    api = fake(teams=[ENG])
    api.shared.lists_team_as(ORG, "eng", privacy="visible")
    assert [each.privacy for each in api.teams(ORG)] == ["visible"]


def test_a_team_only_github_lists_is_listed_after_the_teams_it_holds() -> None:
    api = fake(teams=[ENG])
    other = team_data("other", id=99)
    api.shared.lists_team_also(ORG, other)
    assert api.teams(ORG)[1:] == [other]


def test_a_repo_is_listed_with_the_fields_a_test_says_instead_by_its_name_whatever_the_case() -> (
    None
):
    api = fake(repos=[repo("api")])
    api.lists_repo_as(ORG, "API", visibility="secret")
    assert [each.visibility for each in api.repos(ORG)] == ["secret"]


def test_an_invitation_only_github_lists_is_listed_with_the_orgs() -> None:
    api = fake()
    by_email = InvitationData(None, "direct_member")
    api.shared.lists_invitation_also(ORG, by_email)
    assert api.invitations(ORG) == [by_email]


def test_an_invitation_only_github_lists_for_a_team_is_listed_with_the_teams_alone() -> None:
    api = fake(teams=[ENG])
    to_the_team = InvitationData("alice", "admin")
    api.shared.lists_invitation_also(ORG, to_the_team, team="eng")
    assert (api.team_invitations(ORG, "eng"), api.invitations(ORG)) == ([to_the_team], [])


def test_a_repos_values_are_exactly_what_a_test_says() -> None:
    api = fake(repos=[repo("api", properties=VALUES)], defined=[*VALUES, "team"])
    api.values_of(ORG, "api", {"team": "platform"})
    assert api.property_values(ORG) == {1: {"team": "platform"}}


def test_an_account_with_no_login_is_unknown_to_github() -> None:
    api = fake()
    api.shared.account_is_gone(2)
    assert status_of(lambda: api.login(2)) == 404
    assert api.login(3) == "user-3"


@pytest.mark.parametrize("left_out", ["role", "inherited"])
def test_a_team_list_can_leave_out_each_members_role_or_whether_they_are_inherited(
    left_out: Literal["role", "inherited"],
) -> None:
    api = fake(teams=[ENG], members=[ALICE], in_teams=[TeamMember("eng", 2)])
    api.omits_from_team_lists(left_out)
    [listed] = api.team_members(ORG, "eng")
    assert (listed.role is None, listed.inherited is None) == (
        left_out == "role",
        left_out == "inherited",
    )


# --- the calls it keeps -----------------------------------------------------------------------


def test_every_call_is_logged_in_order_with_its_arguments() -> None:
    api = fake()
    api.teams(ORG)
    api.create_repo(ORG, name="api", visibility="private", properties={})
    api.repos(ORG)
    assert api.shared.calls == [
        ("teams", ORG),
        ("create_repo", ORG, "api", "private", {}),
        ("repos", ORG),
    ]


def test_the_writes_are_the_calls_that_change_github_and_no_read() -> None:
    api = fake()
    api.teams(ORG)
    api.create_repo(ORG, name="api", visibility="private", properties={})
    api.repos(ORG)
    api.set_topics(ORG, "api", ("a",))
    assert api.shared.writes == [
        ("create_repo", ORG, "api", "private", {}),
        ("set_topics", ORG, "api", ("a",)),
    ]


def test_a_write_github_refuses_is_among_the_writes() -> None:
    api = fake(repos=[repo("api")])
    status_of(lambda: api.create_repo(ORG, name="api", visibility="private", properties={}))
    assert api.shared.writes == [("create_repo", ORG, "api", "private", {})]


def test_the_calls_to_one_name_are_those_calls_alone() -> None:
    api = fake()
    api.teams(ORG)
    api.repos(ORG)
    api.teams(ORG)
    assert api.shared.calls_to("teams") == [("teams", ORG), ("teams", ORG)]


# --- what GitHub answers with ----------------------------------------------------------------

READS: dict[str, Callable[[FakeGitHubApi, str], object]] = {
    "teams": lambda api, org: api.teams(org),
    "members": lambda api, org: api.members(org, role="member"),
    "invitations": lambda api, org: api.invitations(org),
    "repos": lambda api, org: api.repos(org),
    "property_values": lambda api, org: api.property_values(org),
    "property_definitions": lambda api, org: api.property_definitions(org),
    "org": lambda api, org: api.org(org),
}

WRITES: dict[str, Callable[[FakeGitHubApi, str], object]] = {
    "create_team": lambda api, org: api.create_team(
        org, name="eng", privacy="closed", parent_id=None
    ),
    "create_repo": lambda api, org: api.create_repo(
        org, name="api", visibility="private", properties={}
    ),
    "invite": lambda api, org: api.invite(org, 2, role="direct_member"),
    "define_properties": lambda api, org: api.define_properties(org, GIVEN),
    "update_org": lambda api, org: api.update_org(org, {"blog": ""}),
}


@pytest.mark.parametrize("read", READS.values(), ids=READS)
def test_a_read_of_an_org_that_isnt_there_is_a_404(
    read: Callable[[FakeGitHubApi, str], object],
) -> None:
    assert status_of(lambda: read(fake(), "no-such-org")) == 404


@pytest.mark.parametrize("write", WRITES.values(), ids=WRITES)
def test_a_write_to_an_org_that_isnt_there_is_a_404(
    write: Callable[[FakeGitHubApi, str], object],
) -> None:
    assert status_of(lambda: write(fake(), "no-such-org")) == 404


NO_TEAM: dict[str, Callable[[FakeGitHubApi], object]] = {
    "members": lambda api: api.team_members(ORG, "ops"),
    "invitations": lambda api: api.team_invitations(ORG, "ops"),
    "update": lambda api: api.update_team(ORG, "ops", {"privacy": "secret"}),
    "delete": lambda api: api.delete_team(ORG, "ops"),
    "add a member": lambda api: api.set_team_membership(ORG, "ops", "user-2"),
    "remove a member": lambda api: api.remove_team_membership(ORG, "ops", "user-2"),
    "a role on a repo": lambda api: api.set_team_repo(ORG, "ops", "api", "pull"),
    "access removed": lambda api: api.remove_team_repo(ORG, "ops", "api"),
}


@pytest.mark.parametrize("call", NO_TEAM.values(), ids=NO_TEAM)
def test_a_call_naming_a_team_that_isnt_there_is_a_404(
    call: Callable[[FakeGitHubApi], object],
) -> None:
    assert status_of(lambda: call(fake(members=[ALICE]))) == 404


NO_REPO: dict[str, Callable[[FakeGitHubApi], object]] = {
    "read": lambda api: api.repo(ORG, "web"),
    "update": lambda api: api.update_repo(ORG, "web", {"has_wiki": False}),
    "topics": lambda api: api.set_topics(ORG, "web", ("a",)),
    "properties": lambda api: api.set_properties(ORG, "web", VALUES),
    "rulesets": lambda api: api.rulesets(ORG, "web"),
    "create a ruleset": lambda api: api.create_ruleset(ORG, "web", BODY),
    "update a ruleset": lambda api: api.update_ruleset(ORG, "web", 1, BODY),
    "delete a ruleset": lambda api: api.delete_ruleset(ORG, "web", 1),
    "its teams": lambda api: api.repo_teams(ORG, "web"),
    "a team's role": lambda api: api.set_team_repo(ORG, "eng", "web", "pull"),
    "a team's access removed": lambda api: api.remove_team_repo(ORG, "eng", "web"),
}


@pytest.mark.parametrize("call", NO_REPO.values(), ids=NO_REPO)
def test_a_call_naming_a_repo_that_isnt_there_is_a_404(
    call: Callable[[FakeGitHubApi], object],
) -> None:
    assert status_of(lambda: call(fake(teams=[ENG], repos=[repo("api")], defined=VALUES))) == 404


def test_a_repo_is_named_whatever_the_case() -> None:
    assert fake(repos=[repo("api")]).repo(ORG, "API").name == "api"


def test_a_login_no_account_has_is_a_404() -> None:
    assert status_of(lambda: fake().account_id("nobody")) == 404


REFUSED: dict[str, Callable[[FakeGitHubApi], object]] = {
    "a name taken, whatever the case": lambda api: api.create_repo(
        ORG, name="API", visibility="private", properties={}
    ),
    "an archived repo changed": lambda api: api.update_repo(ORG, "old", {"has_wiki": False}),
    "values of properties the org doesn't define": lambda api: api.set_properties(
        ORG, "api", VALUES
    ),
    "a setting the org doesn't have": lambda api: api.update_org(ORG, {"no_such_setting": True}),
    "someone in the org already": lambda api: api.invite(ORG, 2, role="direct_member"),
    "no such parent team": lambda api: api.create_team(
        ORG, name="x", privacy="closed", parent_id=99
    ),
    "moved under no such parent team": lambda api: api.update_team(
        ORG, "eng", {"parent_team_id": 99}
    ),
    "a ruleset for no branches": lambda api: api.create_ruleset(ORG, "api", {"name": "x"}),
    "a role by a name GitHub doesn't take": lambda api: api.set_team_repo(
        ORG, "eng", "api", "read"
    ),
}


@pytest.mark.parametrize("call", REFUSED.values(), ids=REFUSED)
def test_a_write_the_in_memory_github_refuses_is_a_422(
    call: Callable[[FakeGitHubApi], object],
) -> None:
    api = fake(
        teams=[ENG],
        members=[ALICE],
        repos=[repo("api"), repo("old", archived=True)],
    )
    assert status_of(lambda: call(api)) == 422


def test_a_ruleset_that_isnt_there_is_a_404() -> None:
    api = fake(repos=[repo("api")])
    assert status_of(lambda: api.update_ruleset(ORG, "api", 99, BODY)) == 404
    assert status_of(lambda: api.delete_ruleset(ORG, "api", 99)) == 404


def test_a_ruleset_is_read_back_with_the_bypass_actors_and_enforcement_sent() -> None:
    api = fake(repos=[repo("api", visibility="public")])
    actor: JSON = {"actor_id": 5, "actor_type": "Team", "bypass_mode": "always"}
    api.create_ruleset(ORG, "api", {**BODY, "bypass_actors": [actor], "enforcement": "evaluate"})
    [read] = api.rulesets(ORG, "api")
    assert (read.name, read.include, read.bypass, read.enforcement) == (
        "main",
        ("refs/heads/main",),
        (actor,),
        "evaluate",
    )
    assert read.rules == {"deletion": {}, "pull_request": {"required_approving_review_count": 1}}


def test_a_teams_role_is_listed_on_the_repo_by_the_name_it_was_written_by() -> None:
    api = fake(teams=[ENG], repos=[repo("api")])
    api.set_team_repo(ORG, "eng", "api", "push")
    assert api.repo_teams(ORG, "api") == [RepoTeamData("eng", "push")]


def test_a_teams_role_may_be_listed_as_any_name() -> None:
    api = fake(teams=[ENG], repos=[repo("api")])
    api.set_team_repo(ORG, "eng", "api", "push")
    api.lists_role_as(ORG, "eng", "api", "release-manager")
    assert [r.permission for r in api.repo_teams(ORG, "api")] == ["release-manager"]


# --- the in-memory GitHub's rules, which the fake leaves to it ----------------------------------


def test_an_archive_keeps_the_repos_property_values() -> None:
    api = fake(repos=[repo("api", properties=VALUES)], defined=VALUES)
    api.update_repo(ORG, "api", {"archived": True})
    [archived] = api.shared.github.repos(ORG).values()
    assert (archived.archived, archived.properties) == (True, VALUES)


def test_a_repo_with_no_property_values_is_archived_with_none() -> None:
    api = fake(repos=[repo("api")])
    api.update_repo(ORG, "api", {"archived": True})
    [archived] = api.shared.github.repos(ORG).values()
    assert (archived.archived, archived.properties) == (True, {})


def test_a_repo_is_unarchived() -> None:
    api = fake(repos=[repo("api", archived=True)])
    api.update_repo(ORG, "api", {"archived": False})
    assert [each.archived for each in api.shared.github.repos(ORG).values()] == [False]


@pytest.mark.parametrize("given", [GIVEN[:1], GIVEN], ids=["one", "both"])
def test_defining_properties_defines_those_sent_and_no_other_each_as_sent(
    given: tuple[Definition, ...],
) -> None:
    api = fake()
    api.define_properties(ORG, given)
    assert api.property_definitions(ORG) == sorted(given, key=lambda d: d.name)


def test_a_definition_given_again_replaces_the_one_the_org_has() -> None:
    api = fake()
    api.define_properties(ORG, GIVEN)
    changed = replace(GIVEN[0], required=True, default_value="x")
    api.define_properties(ORG, (changed,))
    assert api.property_definitions(ORG) == sorted([changed, GIVEN[1]], key=lambda d: d.name)


def test_a_required_definition_with_no_default_value_is_unprocessable() -> None:
    api = fake()
    with pytest.raises(ApiError) as refused:
        api.define_properties(ORG, (replace(GIVEN[0], required=True),))
    assert refused.value.status == 422


def test_a_property_the_org_defines_by_name_is_a_plain_string() -> None:
    api = fake(defined=["team"])
    assert api.property_definitions(ORG) == [Definition("team", "string")]


def test_someone_not_in_the_org_is_invited_when_their_membership_is_set() -> None:
    api = fake()
    api.set_membership(ORG, "user-5", role="admin")
    assert api.invitations(ORG) == [InvitationData("user-5", "admin")]


def test_a_member_is_given_the_role_set_for_them() -> None:
    api = fake(members=[ALICE])
    api.set_membership(ORG, "user-2", role="admin")
    assert api.members(ORG, role="admin") == [2]


def test_removing_a_member_takes_them_out_of_the_orgs_teams_too() -> None:
    api = fake(teams=[ENG], members=[ALICE], in_teams=[TeamMember("eng", 2)])
    api.remove_membership(ORG, "user-2")
    assert api.team_members(ORG, "eng") == []


# --- the shapes it owns, as GitHub's REST API shows them ---------------------------------------


def test_a_team_is_listed_with_its_slug_its_parents_name_and_null_for_what_is_empty() -> None:
    api = fake(teams=[ENG, DEVS])
    api.shared.github.teams(ORG)["devs"] = replace(
        DEVS, id=2, description="", notification_setting=None
    )
    assert api.teams(ORG)[1] == team_data("devs", id=2, parent="Eng", description=None)


def test_a_teams_description_and_notification_setting_are_listed_as_it_holds_them() -> None:
    api = fake(
        teams=[
            Team("Eng", "secret", description="all", notification_setting="notifications_disabled")
        ]
    )
    [listed] = api.teams(ORG)
    assert (listed.privacy, listed.description, listed.notification_setting) == (
        "secret",
        "all",
        "notifications_disabled",
    )


def test_a_team_made_through_the_fake_is_listed_with_the_id_the_in_memory_github_gave() -> None:
    api = fake()
    api.create_team(ORG, name="Eng", privacy="closed", parent_id=None)
    api.create_team(ORG, name="Devs", privacy="closed", parent_id=1)
    assert [(each.id, each.slug, each.parent) for each in api.teams(ORG)] == [
        (1, "eng", None),
        (2, "devs", "Eng"),
    ]


def test_an_org_owner_is_listed_in_a_team_as_a_maintainer() -> None:
    api = fake(teams=[ENG], members=[OWNER], in_teams=[TeamMember("eng", 1)])
    assert api.team_members(ORG, "eng") == [TeamMemberData(1, "maintainer", inherited=False)]


def test_a_member_is_listed_in_a_team_with_the_role_they_hold() -> None:
    api = fake(
        teams=[ENG],
        members=[ALICE, BOB],
        in_teams=[TeamMember("eng", 2), TeamMember("eng", 3, "maintainer")],
    )
    assert api.team_members(ORG, "eng") == [
        TeamMemberData(2, "member", inherited=False),
        TeamMemberData(3, "maintainer", inherited=False),
    ]


def test_someone_in_a_team_only_through_a_child_is_listed_in_it_as_inherited() -> None:
    api = fake(teams=[ENG, DEVS], members=[ALICE], in_teams=[TeamMember("devs", 2)])
    assert api.team_members(ORG, "eng") == [TeamMemberData(2, "member", inherited=True)]


def test_someone_in_a_team_through_a_grandchild_is_listed_in_it_as_inherited() -> None:
    api = fake(
        teams=[ENG, DEVS, Team("web", "closed", "devs")],
        members=[ALICE],
        in_teams=[TeamMember("web", 2)],
    )
    assert api.team_members(ORG, "eng") == [TeamMemberData(2, "member", inherited=True)]


def test_someone_in_a_team_and_through_a_child_is_listed_once_as_in_it_directly() -> None:
    api = fake(
        teams=[ENG, DEVS],
        members=[ALICE],
        in_teams=[TeamMember("eng", 2, "maintainer"), TeamMember("devs", 2)],
    )
    assert api.team_members(ORG, "eng") == [TeamMemberData(2, "maintainer", inherited=False)]


def test_someone_in_two_child_teams_is_listed_once() -> None:
    api = fake(
        teams=[ENG, DEVS, Team("web", "closed", "eng")],
        members=[ALICE],
        in_teams=[TeamMember("devs", 2), TeamMember("web", 2)],
    )
    assert api.team_members(ORG, "eng") == [TeamMemberData(2, "member", inherited=True)]


def test_a_team_lists_no_one_through_its_parent() -> None:
    api = fake(teams=[ENG, DEVS], members=[ALICE], in_teams=[TeamMember("eng", 2)])
    assert api.team_members(ORG, "devs") == []


def test_someone_only_invited_is_no_member_of_the_team_but_an_invitation_to_it() -> None:
    pending = OrgMember(3, "member", pending=True)
    api = fake(teams=[ENG], members=[pending], in_teams=[TeamMember("eng", 3)])
    assert api.team_members(ORG, "eng") == []
    assert api.team_invitations(ORG, "eng") == [InvitationData("user-3", "direct_member")]


def test_someone_invited_as_an_owner_is_an_admin_invitation() -> None:
    pending = OrgMember(3, "owner", pending=True)
    api = fake(teams=[ENG], members=[pending], in_teams=[TeamMember("eng", 3)])
    assert api.team_invitations(ORG, "eng") == [InvitationData("user-3", "admin")]


def test_an_invitation_to_a_team_is_listed_by_the_login_a_test_names() -> None:
    api = FakeGitHubApi(ORG, accounts={3: "bob"})
    api.shared.github.seed_teams(ORG, [ENG])
    api.shared.github.seed_members(ORG, [OrgMember(3, "member", pending=True)])
    api.shared.github.seed_team_members(ORG, [TeamMember("eng", 3)])
    assert api.team_invitations(ORG, "eng") == [InvitationData("bob", "direct_member")]


def test_an_invitation_to_the_team_is_none_of_another_teams() -> None:
    pending = OrgMember(3, "member", pending=True)
    api = fake(
        teams=[ENG, Team("ops", "closed")], members=[pending], in_teams=[TeamMember("eng", 3)]
    )
    assert api.team_invitations(ORG, "ops") == []


def test_the_orgs_members_are_listed_by_role_as_github_names_it_and_never_those_invited() -> None:
    api = fake(members=[OWNER, ALICE, OrgMember(4, "owner", pending=True)])
    assert (api.members(ORG, role="admin"), api.members(ORG, role="member")) == ([1], [2])


def test_an_invitation_is_listed_by_the_role_github_names_it() -> None:
    api = fake(members=[OrgMember(2, "member", pending=True), OrgMember(3, "owner", pending=True)])
    assert api.invitations(ORG) == [
        InvitationData("user-2", "direct_member"),
        InvitationData("user-3", "admin"),
    ]


def test_a_repo_is_listed_with_the_settings_the_orgs_listing_holds_and_null_for_empty_text() -> (
    None
):
    held = ProviderSettings(has_wiki=False, allow_squash_merge=False, description="")
    api = fake(
        repos=[repo("api", visibility="public", topics=("a",), archived=True, provider=held)]
    )
    assert api.repos(ORG) == [
        RepoData(
            1,
            "api",
            "public",
            ("a",),
            True,
            {"has_wiki": False, "description": None, "homepage": None},
        )
    ]


def test_a_repo_read_by_its_name_gives_every_setting_and_its_custom_properties() -> None:
    held = ProviderSettings(has_wiki=False, allow_squash_merge=False, description="the API")
    api = fake(repos=[repo("api", provider=held, properties=VALUES)], defined=VALUES)
    read = api.repo(ORG, "api")
    assert read.settings == {
        "has_wiki": False,
        "allow_squash_merge": False,
        "description": "the API",
        "homepage": None,
    }
    assert read.properties == VALUES


def test_a_repo_no_test_says_is_listed_as_the_in_memory_github_holds_it() -> None:
    api = fake(repos=[repo("api")])
    assert api.repos(ORG) == [repo_data("api", settings={"description": None, "homepage": None})]


def test_a_repos_values_are_those_of_the_properties_the_org_defines() -> None:
    api = fake(repos=[repo("api", properties=VALUES)], defined=VALUES)
    assert api.property_values(ORG) == {1: VALUES}


def test_a_repos_values_are_given_only_for_the_properties_the_org_defines() -> None:
    api = fake(repos=[repo("api", properties=VALUES)], defined=["treepos_owner", "team"])
    assert api.property_values(ORG) == {1: {"treepos_owner": VALUES["treepos_owner"]}}


def test_a_repo_with_no_values_has_none() -> None:
    api = fake(repos=[repo("api")], defined=VALUES)
    assert api.property_values(ORG) == {}


def test_a_repo_given_values_through_the_fake_has_them() -> None:
    api = fake(repos=[repo("api")], defined=VALUES)
    api.set_properties(ORG, "api", VALUES)
    assert api.property_values(ORG) == {1: VALUES}


def test_setting_values_again_replaces_the_values_a_test_said_the_repo_holds() -> None:
    api = fake(repos=[repo("api")], defined=VALUES)
    api.values_of(ORG, "api", {"team": "platform"})
    api.set_properties(ORG, "api", VALUES)
    assert api.property_values(ORG) == {1: VALUES}


def test_the_properties_an_org_defines_are_listed_by_name() -> None:
    api = fake(defined=["team", "area"])
    assert [each.name for each in api.property_definitions(ORG)] == ["area", "team"]


def test_an_account_is_named_by_the_login_given_or_user_and_its_id() -> None:
    api = FakeGitHubApi(ORG, accounts={2: "alice"})
    assert (api.login(2), api.login(7)) == ("alice", "user-7")


def test_a_login_is_the_account_it_names() -> None:
    api = FakeGitHubApi(ORG, accounts={2: "alice"})
    assert (api.account_id("alice"), api.account_id("user-7")) == (2, 7)


def test_the_org_is_given_with_its_plan_and_settings() -> None:
    api = fake()
    api.shared.github.plans[ORG] = "team"
    answer = api.org(ORG)
    assert (answer.plan, answer.settings["default_repository_permission"]) == ("team", "read")


def test_members_creating_only_private_repos_is_refused_even_on_the_way_to_both() -> None:
    api = fake()
    api.update_org(ORG, dict.fromkeys(CREATING, False))
    assert status_of(lambda: api.update_org(ORG, dict.fromkeys(CREATING, True))) == 422
    assert status_of(lambda: api.update_org(ORG, {CREATES_PRIVATE: True})) == 422


def test_members_may_create_repos_where_they_may_create_public_ones() -> None:
    api = fake()
    api.update_org(ORG, dict.fromkeys(CREATING, False))
    api.update_org(ORG, {CREATES_PUBLIC: True})
    assert [api.org(ORG).settings[name] for name in CREATING] == [True, True, False]


def test_an_empty_profile_setting_is_left_out_but_the_description_is_null() -> None:
    settings = fake().org(ORG).settings
    assert [name for name in PROFILE if settings.get(name) is not None] == []
    assert ("blog" in settings, settings["description"]) == (False, None)


def test_an_empty_setting_only_owners_see_is_given_as_null() -> None:
    settings = fake().org(ORG).settings
    assert [(name, settings[name]) for name in PRIVATE] == [("billing_email", None)]


def test_a_profile_setting_that_holds_something_is_given() -> None:
    api = fake()
    api.update_org(ORG, {"blog": "https://acme.test"})
    assert api.org(ORG).settings["blog"] == "https://acme.test"
