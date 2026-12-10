"""The org's members and invitations, read and changed: the org members protocol over githubkit."""

from typing import Literal

from treepos.adapters.github_api.api.people import InvitationData
from treepos.adapters.github_api.githubkit_api.shared import SharedClient
from treepos.adapters.github_api.githubkit_api.transport import PER_PAGE, Transport


class OrgMembersClient:
    """Fills `OrgMembersApi`."""

    def __init__(self, transport: Transport) -> None:
        self._t, self._shared = transport, SharedClient(transport)

    def members(self, org: str, *, role: Literal["admin", "member"]) -> list[int]:
        return self._shared.members(org, role=role)

    def account_id(self, login: str) -> int:
        return self._shared.account_id(login)

    def login(self, account_id: int) -> str:
        return self._shared.login(account_id)

    def invitations(self, org: str) -> list[InvitationData]:
        rest = self._t.rest
        listed = self._t.call(
            lambda: list(
                rest.paginate(rest.orgs.list_pending_invitations, org=org, per_page=PER_PAGE)
            )
        )
        return [InvitationData(each.login, each.role) for each in listed]

    def invite(self, org: str, account_id: int, *, role: Literal["admin", "direct_member"]) -> None:
        orgs = self._t.rest.orgs
        self._t.call(lambda: orgs.create_invitation(org, invitee_id=account_id, role=role))

    def membership_state(self, org: str, login: str) -> str | None:
        orgs = self._t.rest.orgs
        return self._shared.membership_state(
            f"{login}'s membership of {org}",
            lambda: orgs.get_membership_for_user(org, login).json(),
        )

    def set_membership(self, org: str, login: str, *, role: Literal["admin", "member"]) -> None:
        orgs = self._t.rest.orgs
        self._t.call(lambda: orgs.set_membership_for_user(org, login, role=role))

    def remove_membership(self, org: str, login: str) -> None:
        self._t.call(lambda: self._t.rest.orgs.remove_membership_for_user(org, login))
