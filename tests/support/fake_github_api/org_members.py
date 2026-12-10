"""The fake of GitHub's org membership endpoints, over the in-memory GitHub's org members writer."""

from typing import Literal

from tests.support.fake_github_api.shared import INVITED_AS, ROLES, SharedFake
from treepos.adapters.github_api.api.people import InvitationData
from treepos.adapters.memory_github.org_members import OrgMembersWriter
from treepos.github.org_member.operations import Invite, Remove, SetRole


class FakeOrgMembersApi:
    def __init__(self, shared: SharedFake) -> None:
        self.shared = shared

    def members(self, org: str, *, role: Literal["admin", "member"]) -> list[int]:
        return self.shared.members(org, role=role)

    def account_id(self, login: str) -> int:
        return self.shared.account_id(login)

    def login(self, account_id: int) -> str:
        return self.shared.login(account_id)

    def invitations(self, org: str) -> list[InvitationData]:
        self.shared.call("invitations", org)
        self.shared.known(org)
        pending = [
            InvitationData(self.shared.named(m.account), INVITED_AS[m.role])
            for m in self.shared.org_members(org).values()
            if m.pending
        ]
        return pending + self.shared.invitations_also(org)

    def invite(self, org: str, account_id: int, *, role: Literal["admin", "direct_member"]) -> None:
        self.shared.call_writing("invite", org, account_id, role)
        self.shared.known(org)
        self.shared.write(
            lambda: OrgMembersWriter(self.shared.github).run(org, Invite(account_id, ROLES[role]))
        )

    def membership_state(self, org: str, login: str) -> str | None:
        self.shared.call("membership_state", org, login)
        self.shared.known(org)
        member = self.shared.org_members(org).get(self.shared.account_id(login))
        return None if member is None else "pending" if member.pending else "active"

    def set_membership(self, org: str, login: str, *, role: Literal["admin", "member"]) -> None:
        self.shared.call_writing("set_membership", org, login, role)
        self.shared.known(org)
        account = self.shared.account_id(login)
        operation = (
            SetRole(account, ROLES[role], expect={})
            if account in self.shared.org_members(org)
            else Invite(account, ROLES[role])  # GitHub invites someone not in the org
        )
        self.shared.write(lambda: OrgMembersWriter(self.shared.github).run(org, operation))

    def remove_membership(self, org: str, login: str) -> None:
        self.shared.call_writing("remove_membership", org, login)
        self.shared.known(org)
        account = self.shared.account_id(login)
        self.shared.write(
            lambda: OrgMembersWriter(self.shared.github).run(org, Remove(account, expect={}))
        )
