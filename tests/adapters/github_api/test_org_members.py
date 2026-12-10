"""An org's members over GitHub's API: the reader and writer, run over a fake of the client
protocol, against the org members contract and for what's particular to GitHub's API."""

from collections.abc import Iterable

import pytest
from tests.contracts.org_members import ORG, OrgMembersContract
from tests.support.api_errors import bad_gateway, not_found, retried, unprocessable
from tests.support.fake_github_api.org_members import FakeOrgMembersApi
from tests.support.fake_github_api.shared import SharedFake

from treepos.adapters.github_api.api.people import InvitationData
from treepos.adapters.github_api.org_members import OrgMembersReader, OrgMembersWriter
from treepos.github.org_member.model import OrgMember, Role
from treepos.github.org_member.operations import Invite, OrgMemberOperation, Remove, SetRole
from treepos.ports.github import Reader, ReadError, Writer, WriteRefused

WILL = OrgMember(1, "owner")


def fake_with(*members: OrgMember) -> FakeOrgMembersApi:
    api = FakeOrgMembersApi(SharedFake(ORG, accounts={1: "will", 2: "alice", 3: "bob", 4: "carol"}))
    api.shared.github.seed_members(ORG, members)
    return api


class TestApiOrgMembers(OrgMembersContract):
    def make(
        self, members: Iterable[OrgMember]
    ) -> tuple[Reader[OrgMember], Writer[OrgMemberOperation]]:
        api = fake_with(*members)
        return OrgMembersReader(api), OrgMembersWriter(api)


@pytest.mark.parametrize("role", ["member", "owner"])
def test_someone_invited_is_read_as_pending_in_the_role_they_were_invited_to(role: Role) -> None:
    api = fake_with(OrgMember(3, role, pending=True))
    assert OrgMembersReader(api).read(ORG)["3"] == OrgMember(3, role, pending=True)


@pytest.mark.parametrize(
    "invitation",
    [InvitationData(None, "direct_member"), InvitationData("bob", "billing_manager")],
    ids=["by email", "to another role"],
)
def test_an_invitation_by_email_or_to_another_role_is_no_one_treepos_declares(
    invitation: InvitationData,
) -> None:
    api = fake_with(WILL)
    api.shared.lists_invitation_also(ORG, invitation)
    assert OrgMembersReader(api).read(ORG) == {"1": WILL}


def test_a_member_also_invited_is_read_as_the_member_github_holds_them_as() -> None:
    api = fake_with(WILL, OrgMember(2, "member"))
    api.shared.lists_invitation_also(ORG, InvitationData("alice", "admin"))
    assert OrgMembersReader(api).read(ORG)["2"] == OrgMember(2, "member")


def test_a_read_that_fails_is_a_read_error_never_an_org_with_no_members() -> None:
    api = fake_with(WILL)
    api.shared.fail(bad_gateway())
    with pytest.raises(ReadError, match="acme's members can't be read: GitHub answered 502"):
        OrgMembersReader(api).read(ORG)


@pytest.mark.parametrize("role", ["member", "owner"])
def test_someone_is_invited_in_githubs_name_for_their_role(role: Role) -> None:
    api = fake_with(WILL)
    OrgMembersWriter(api).run(ORG, Invite(2, role))
    assert OrgMembersReader(api).read(ORG)["2"] == OrgMember(2, role, pending=True)


@pytest.mark.parametrize("account", [3, 4], ids=["only invited", "not in the org"])
def test_the_role_of_someone_not_in_the_org_or_only_invited_isnt_set(account: int) -> None:
    api = fake_with(WILL, OrgMember(3, "member", pending=True))
    with pytest.raises(WriteRefused, match=f"account {account} in acme isn't a member"):
        OrgMembersWriter(api).run(ORG, SetRole(account, "owner", expect={}))
    assert api.shared.writes == []


def test_an_account_with_no_login_is_refused_naming_it() -> None:
    api = fake_with(WILL)
    api.shared.account_is_gone(9)
    with pytest.raises(WriteRefused, match="account 9 in acme has no login"):
        OrgMembersWriter(api).run(ORG, Remove(9, expect={}))


def test_a_write_github_refuses_is_refused_naming_the_account() -> None:
    api = fake_with(WILL)
    api.shared.fail(bad_gateway(), on=["invite"])
    with pytest.raises(WriteRefused, match="account 2 in acme: GitHub answered 502"):
        OrgMembersWriter(api).run(ORG, Invite(2, "member"))


def test_a_removal_tried_again_that_github_then_cant_find_was_carried_out() -> None:
    api = fake_with(OrgMember(2, "member"))
    api.shared.fail(retried(404), on=["remove_membership"])
    OrgMembersWriter(api).run(ORG, Remove(2, expect={}))


def test_a_removal_github_cant_find_without_trying_it_again_is_refused() -> None:
    api = fake_with(OrgMember(2, "member"))
    api.shared.fail(not_found(), on=["remove_membership"])
    with pytest.raises(WriteRefused, match="404"):
        OrgMembersWriter(api).run(ORG, Remove(2, expect={}))


@pytest.mark.parametrize(
    "there",
    [OrgMember(2, "owner", pending=True), OrgMember(2, "owner")],
    ids=["invited in that role", "a member in it"],
)
def test_an_invitation_tried_again_and_then_refused_is_done_where_they_read_back(
    there: OrgMember,
) -> None:
    api = fake_with(WILL, there)  # GitHub invited them before its answer was lost
    api.shared.fail(retried(422), on=["invite"])
    OrgMembersWriter(api).run(ORG, Invite(2, "owner"))


@pytest.mark.parametrize(
    ("there", "status"),
    [
        ((OrgMember(2, "member", pending=True),), 422),
        ((OrgMember(2, "member"),), 422),
        ((), 502),
    ],
    ids=["invited in another role", "a member in another", "not there"],
)
def test_an_invitation_tried_again_and_then_refused_is_refused_where_they_dont_read_back(
    there: tuple[OrgMember, ...], status: int
) -> None:
    api = fake_with(WILL, *there)
    api.shared.fail(retried(status), on=["invite"])
    with pytest.raises(WriteRefused, match=str(status)):
        OrgMembersWriter(api).run(ORG, Invite(2, "owner"))


def test_an_invitation_refused_without_being_tried_again_is_refused_whatever_reads() -> None:
    api = fake_with(WILL, OrgMember(2, "owner", pending=True))
    api.shared.fail(unprocessable("Validation Failed: already invited"), on=["invite"])
    with pytest.raises(WriteRefused, match="already invited"):
        OrgMembersWriter(api).run(ORG, Invite(2, "owner"))
