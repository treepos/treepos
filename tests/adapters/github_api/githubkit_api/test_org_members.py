"""The org's invitations and memberships, read and changed."""

import httpx
import pytest
import respx
from tests.support.github_answers import (
    API,
    invitation,
    membership,
    user,
)
from tests.support.githubkit_client import quick_transport, sent

from treepos.adapters.github_api.api.people import InvitationData
from treepos.adapters.github_api.githubkit_api.org_members import OrgMembersClient


@pytest.fixture
def api() -> OrgMembersClient:
    return OrgMembersClient(quick_transport())


@respx.mock
def test_invitations_are_read_with_the_invitees_login_and_role(api: OrgMembersClient) -> None:
    respx.get(f"{API}/orgs/acme/invitations", params={"per_page": "100"}).mock(
        return_value=httpx.Response(
            200, json=[invitation(50, "bob", "direct_member"), invitation(51, None, "admin")]
        )
    )
    assert api.invitations("acme") == [
        InvitationData("bob", "direct_member"),
        InvitationData(None, "admin"),
    ]


@respx.mock
def test_an_invitation_names_the_invitee_by_id(api: OrgMembersClient) -> None:
    invited = respx.post(f"{API}/orgs/acme/invitations").mock(
        return_value=httpx.Response(201, json=invitation(52, "alice", "direct_member"))
    )
    api.invite("acme", 2, role="direct_member")
    assert sent(invited) == {"invitee_id": 2, "role": "direct_member"}


@respx.mock
def test_a_role_is_set_by_login(api: OrgMembersClient) -> None:
    put = respx.put(f"{API}/orgs/acme/memberships/alice").mock(
        return_value=httpx.Response(200, json=membership("active", "admin"))
    )
    api.set_membership("acme", "alice", role="admin")
    assert sent(put) == {"role": "admin"}


@respx.mock
def test_a_membership_is_removed_by_login(api: OrgMembersClient) -> None:
    deleted = respx.delete(f"{API}/orgs/acme/memberships/bob").mock(
        return_value=httpx.Response(204)
    )
    api.remove_membership("acme", "bob")
    assert deleted.called


@respx.mock
def test_a_membership_state_is_read(api: OrgMembersClient) -> None:
    respx.get(f"{API}/orgs/acme/memberships/alice").mock(
        return_value=httpx.Response(200, json=membership("pending"))
    )
    assert api.membership_state("acme", "alice") == "pending"


@respx.mock
def test_no_membership_state_is_read_where_github_has_no_membership(api: OrgMembersClient) -> None:
    respx.get(f"{API}/orgs/acme/memberships/bob").mock(
        return_value=httpx.Response(404, json={"message": "Not Found"})
    )
    assert api.membership_state("acme", "bob") is None


@respx.mock
def test_the_orgs_members_and_accounts_are_read_as_the_shared_client_reads_them(
    api: OrgMembersClient,
) -> None:
    respx.get(f"{API}/orgs/acme/members", params={"role": "member", "per_page": "100"}).mock(
        return_value=httpx.Response(200, json=[user(2, "alice")])
    )
    respx.get(f"{API}/users/bob").mock(return_value=httpx.Response(200, json=user(3, "bob")))
    respx.get(f"{API}/user/3").mock(return_value=httpx.Response(200, json=user(3, "bob")))
    read = (api.members("acme", role="member"), api.account_id("bob"), api.login(3))
    assert read == ([2], 3, "bob")
