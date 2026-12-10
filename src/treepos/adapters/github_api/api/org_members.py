"""An org's members and invitations, as GitHub's REST API lists and changes them."""

from typing import Literal, Protocol

from treepos.adapters.github_api.api.people import AccountLookup, InvitationData, MembersListing


class OrgMembersApi(MembersListing, AccountLookup, Protocol):
    def invitations(self, org: str) -> list[InvitationData]:
        """Every invitation to `org` not yet accepted, every page of them."""
        ...

    def invite(
        self, org: str, account_id: int, *, role: Literal["admin", "direct_member"]
    ) -> None: ...

    def membership_state(self, org: str, login: str) -> str | None:
        """`active` or `pending`, GitHub's state for `login` in `org`; none if they're neither."""
        ...

    def set_membership(self, org: str, login: str, *, role: Literal["admin", "member"]) -> None:
        """Set a member's role; GitHub invites someone not in the org instead."""
        ...

    def remove_membership(self, org: str, login: str) -> None:
        """Remove a member, or cancel their invitation, as GitHub documents."""
        ...
