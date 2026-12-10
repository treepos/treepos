"""An org's members over GitHub's API: its members and invitations read into the model, and each
operation written.

GitHub lists owners and plain members apart, each by account ID, and invitations by the invitee's
login, which is looked up for its ID, a call each. An invitation to be a member or an owner is
someone pending in that role, unless they're a member already, which GitHub holds them as; one to
another role, such as a billing manager's, or by email, is no one treepos declares, so it isn't
read. The reader reads what its token may see: one that isn't the org's sees only its public
members, and one that isn't an owner's can't list invitations, so the credential is what ensures
a read is the org's whole. Any call failing is a `ReadError`, never an org with no members.

GitHub names a member by login in a change or a removal, so the login is looked up from the ID
first. A role is set only on someone who's accepted, as the contract says, where GitHub would
invite anyone else. A write is made as `writing.py` says, a refusal naming the account; an
invitation is read back by the account and its role, in the org's lists of members and
invitations, which can show it only some moments on.
"""

from collections.abc import Callable, Mapping
from functools import partial
from typing import Literal, assert_never

from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.api.org_members import OrgMembersApi
from treepos.adapters.github_api.writing import Done, gone, write
from treepos.github.org_member.key import address
from treepos.github.org_member.model import OrgMember, Role
from treepos.github.org_member.operations import Invite, OrgMemberOperation, Remove, SetRole
from treepos.ports.github import ReadError, WriteRefused

_INVITE_AS: Mapping[Role, Literal["admin", "direct_member"]] = {
    "member": "direct_member",
    "owner": "admin",
}
_INVITED_AS: Mapping[str, Role] = {github: role for role, github in _INVITE_AS.items()}


class OrgMembersReader:
    def __init__(self, api: OrgMembersApi) -> None:
        self._api = api

    def read(self, org: str) -> Mapping[str, OrgMember]:
        try:
            owners, plain = (
                self._api.members(org, role="admin"),
                self._api.members(org, role="member"),
            )
            invited = [
                OrgMember(self._api.account_id(each.login), _INVITED_AS[each.role], pending=True)
                for each in self._api.invitations(org)
                if each.login is not None and each.role in _INVITED_AS
            ]
        except ApiError as error:
            raise ReadError(f"{org}'s members can't be read: {error}") from error
        members = {
            address(member.account): member
            for member in (
                *(OrgMember(account, "owner") for account in owners),
                *(OrgMember(account, "member") for account in plain),
            )
        }
        return members | {
            address(i.account): i for i in invited if address(i.account) not in members
        }


class OrgMembersWriter:
    def __init__(self, api: OrgMembersApi) -> None:
        self._api = api

    def run(self, org: str, operation: OrgMemberOperation) -> None:
        account = operation.account
        match operation:
            case Invite(role=role):
                invite_as = _INVITE_AS[role]
                invite = partial(self._api.invite, org, account, role=invite_as)
                self._write(org, account, invite, done=lambda _: self._invited(org, account, role))
            case SetRole(role=role):
                login = self._login(org, account)
                state = self._read(org, account, lambda: self._api.membership_state(org, login))
                if state != "active":
                    raise WriteRefused(f"account {account} in {org} isn't a member who's accepted")
                self._write(
                    org, account, lambda: self._api.set_membership(org, login, role=_member(role))
                )
            case Remove():
                login = self._login(org, account)
                remove = partial(self._api.remove_membership, org, login)
                self._write(org, account, remove, done=gone)
            case _:
                assert_never(operation)

    def _invited(self, org: str, account: int, role: Role) -> bool:
        """Whether `account` reads back invited as `role`, or a member in it, as an invitation of
        them GitHub took leaves them."""
        try:
            found = OrgMembersReader(self._api).read(org).get(address(account))
        except ReadError:
            return False
        return found is not None and found.role == role

    def _login(self, org: str, account: int) -> str:
        try:
            return self._api.login(account)
        except ApiError as error:
            raise WriteRefused(
                f"account {account} in {org} has no login GitHub gives: {error}"
            ) from error

    def _read[T](self, org: str, account: int, read: Callable[[], T]) -> T:
        try:
            return read()
        except ApiError as error:
            raise WriteRefused(f"account {account} in {org}: {error}") from error

    def _write(
        self,
        org: str,
        account: int,
        call: Callable[[], None],
        *,
        done: Done | None = None,
    ) -> None:
        write(f"account {account} in {org}", call, done=done)


def _member(role: Role) -> Literal["admin", "member"]:
    return "admin" if role == "owner" else "member"
