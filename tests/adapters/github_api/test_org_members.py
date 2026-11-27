"""An org's members over GitHub's API: what the reader and writer ask the client protocol, and
make of it."""

from typing import Literal

import pytest

from treepos.adapters.github_api.api import ApiError, InvitationData
from treepos.adapters.github_api.org_members import OrgMembersReader, OrgMembersWriter
from treepos.github.org_member.model import OrgMember
from treepos.github.org_member.operations import Invite, Remove, SetRole
from treepos.ports.github import ReadError, WriteRefused

LOGINS = {1: "will", 2: "alice", 3: "bob", 4: "carol"}


class Recorded:
    """A client protocol answering from owners, members and invitations, recording each write."""

    def __init__(
        self,
        owners: list[int] | None = None,
        members: list[int] | None = None,
        invitations: list[InvitationData] | None = None,
        *,
        fails: bool = False,
    ) -> None:
        self.owners, self.plain = owners or [], members or []
        self.invited, self.fails = invitations or [], fails
        self.calls = list[tuple[object, ...]]()

    def _answer(self) -> None:
        if self.fails:
            raise ApiError("GitHub answered 502: Bad Gateway", status=502)

    def members(self, org: str, *, role: Literal["admin", "member"]) -> list[int]:
        self._answer()
        return self.owners if role == "admin" else self.plain

    def invitations(self, org: str) -> list[InvitationData]:
        self._answer()
        return self.invited

    def account_id(self, login: str) -> int:
        self._answer()
        return next(account for account, name in LOGINS.items() if name == login)

    def login(self, account_id: int) -> str:
        self._answer()
        if account_id not in LOGINS:
            raise ApiError("GitHub answered 404: Not Found", status=404)
        return LOGINS[account_id]

    def invite(self, org: str, account_id: int, *, role: Literal["admin", "direct_member"]) -> None:
        self._answer()
        self.calls.append(("invite", org, account_id, role))

    def membership_state(self, org: str, login: str) -> str | None:
        self._answer()
        account = next(account for account, name in LOGINS.items() if name == login)
        if account in self.owners or account in self.plain:
            return "active"
        return "pending" if any(i.login == login for i in self.invited) else None

    def set_membership(self, org: str, login: str, *, role: Literal["admin", "member"]) -> None:
        self._answer()
        self.calls.append(("set", org, login, role))

    def remove_membership(self, org: str, login: str) -> None:
        self._answer()
        self.calls.append(("remove", org, login))


def test_owners_members_and_invitees_are_read_by_account_each_in_their_role() -> None:
    invited = [InvitationData("bob", "direct_member"), InvitationData("carol", "admin")]
    reader = OrgMembersReader(Recorded([1], [2], invited))
    assert reader.read("acme") == {
        "1": OrgMember(1, "owner"),
        "2": OrgMember(2, "member"),
        "3": OrgMember(3, "member", pending=True),
        "4": OrgMember(4, "owner", pending=True),
    }


def test_an_invitation_by_email_or_to_another_role_is_no_one_treepos_declares() -> None:
    invited = [InvitationData(None, "direct_member"), InvitationData("bob", "billing_manager")]
    assert OrgMembersReader(Recorded([1], [], invited)).read("acme") == {"1": OrgMember(1, "owner")}


def test_a_read_that_fails_is_a_read_error_never_an_org_with_no_members() -> None:
    with pytest.raises(ReadError, match="acme's members can't be read: GitHub answered 502"):
        OrgMembersReader(Recorded(fails=True)).read("acme")


def test_someone_is_invited_by_account_in_githubs_name_for_their_role() -> None:
    api = Recorded()
    OrgMembersWriter(api).run("acme", Invite(2, "member"))
    OrgMembersWriter(api).run("acme", Invite(3, "owner"))
    assert api.calls == [("invite", "acme", 2, "direct_member"), ("invite", "acme", 3, "admin")]


def test_a_member_also_invited_is_read_as_the_member_github_holds_them_as() -> None:
    reader = OrgMembersReader(Recorded([1], [2], [InvitationData("alice", "admin")]))
    assert reader.read("acme") == {"1": OrgMember(1, "owner"), "2": OrgMember(2, "member")}


def test_the_role_of_someone_not_in_the_org_or_only_invited_isnt_set() -> None:
    api = Recorded([1], [], [InvitationData("bob", "direct_member")])
    for account in (3, 4):
        with pytest.raises(WriteRefused, match=f"account {account} in acme isn't a member"):
            OrgMembersWriter(api).run("acme", SetRole(account, "owner", expect={}))
    assert api.calls == []


def test_a_role_is_set_and_a_member_removed_by_the_login_their_account_has() -> None:
    api = Recorded([], [2])
    OrgMembersWriter(api).run("acme", SetRole(2, "owner", expect={}))
    OrgMembersWriter(api).run("acme", Remove(3, expect={}))
    assert api.calls == [("set", "acme", "alice", "admin"), ("remove", "acme", "bob")]


def test_an_account_with_no_login_is_refused_naming_it() -> None:
    with pytest.raises(WriteRefused, match="account 9 in acme has no login"):
        OrgMembersWriter(Recorded()).run("acme", Remove(9, expect={}))


def test_a_write_github_refuses_is_refused_naming_the_account() -> None:
    with pytest.raises(WriteRefused, match="account 2 in acme: GitHub answered 502"):
        OrgMembersWriter(Recorded(fails=True)).run("acme", Invite(2, "member"))
