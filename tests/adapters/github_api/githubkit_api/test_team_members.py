"""A team's members, invitations and memberships, read and changed."""

import httpx
import pytest
import respx
from tests.support.github_answers import (
    API,
    invitation,
    membership,
    team,
    user,
)
from tests.support.github_data import team_data
from tests.support.githubkit_client import quick_transport, sent

from treepos.adapters.github_api.api.people import InvitationData
from treepos.adapters.github_api.api.team_members import TeamMemberData
from treepos.adapters.github_api.githubkit_api.team_members import TeamMembersClient


@pytest.fixture
def api() -> TeamMembersClient:
    return TeamMembersClient(quick_transport())


@respx.mock
def test_a_teams_members_are_read_with_their_role_and_whether_inherited_where_github_says(
    api: TeamMembersClient,
) -> None:
    said = user(2, "alice") | {"role": "maintainer", "inherited": False}
    respx.get(f"{API}/orgs/acme/teams/devs/members", params={"per_page": "100"}).mock(
        return_value=httpx.Response(200, json=[said, user(3, "bob")])
    )
    assert api.team_members("acme", "devs") == [
        TeamMemberData(2, "maintainer", False),
        TeamMemberData(3, None, None),
    ]


@respx.mock
def test_a_teams_invitations_are_read_with_each_invitees_login(api: TeamMembersClient) -> None:
    respx.get(f"{API}/orgs/acme/teams/devs/invitations", params={"per_page": "100"}).mock(
        return_value=httpx.Response(200, json=[invitation(60, "bob", "direct_member")])
    )
    assert api.team_invitations("acme", "devs") == [InvitationData("bob", "direct_member")]


@respx.mock
def test_a_team_membership_is_set_plain_by_login(api: TeamMembersClient) -> None:
    put = respx.put(f"{API}/orgs/acme/teams/devs/memberships/alice").mock(
        return_value=httpx.Response(200, json=membership("active"))
    )
    api.set_team_membership("acme", "devs", "alice")
    assert sent(put) == {"role": "member"}


@respx.mock
def test_a_team_membership_is_removed_by_login(api: TeamMembersClient) -> None:
    deleted = respx.delete(f"{API}/orgs/acme/teams/devs/memberships/bob").mock(
        return_value=httpx.Response(204)
    )
    api.remove_team_membership("acme", "devs", "bob")
    assert deleted.called


@respx.mock
def test_a_team_membership_state_is_read(api: TeamMembersClient) -> None:
    respx.get(f"{API}/orgs/acme/teams/devs/memberships/alice").mock(
        return_value=httpx.Response(200, json=membership("active"))
    )
    assert api.team_membership_state("acme", "devs", "alice") == "active"


@respx.mock
def test_no_team_membership_state_is_read_where_github_has_none(api: TeamMembersClient) -> None:
    respx.get(f"{API}/orgs/acme/teams/devs/memberships/bob").mock(
        return_value=httpx.Response(404, json={"message": "Not Found"})
    )
    assert api.team_membership_state("acme", "devs", "bob") is None


@respx.mock
def test_the_orgs_teams_members_and_accounts_are_read_as_the_shared_client_reads_them(
    api: TeamMembersClient,
) -> None:
    respx.get(f"{API}/orgs/acme/teams").mock(
        return_value=httpx.Response(200, json=[team(1, "eng")])
    )
    respx.get(f"{API}/orgs/acme/members", params={"role": "admin", "per_page": "100"}).mock(
        return_value=httpx.Response(200, json=[user(1, "will")])
    )
    respx.get(f"{API}/users/bob").mock(return_value=httpx.Response(200, json=user(3, "bob")))
    respx.get(f"{API}/user/3").mock(return_value=httpx.Response(200, json=user(3, "bob")))
    read = (
        api.teams("acme"),
        api.members("acme", role="admin"),
        api.account_id("bob"),
        api.login(3),
    )
    assert read == ([team_data("eng", name="Eng")], [1], 3, "bob")
