"""What org members and team members both read of the org's people: its members in a role, an
account's ID by its login and its login by its ID, and the invitation data both list."""

from dataclasses import dataclass
from typing import Literal, Protocol


@dataclass(frozen=True)
class InvitationData:
    """An org invitation as GitHub's REST API gives it."""

    login: str | None  # the invitee's; none for an invitation by email
    role: str  # GitHub's name for it: `direct_member`, `admin`, `billing_manager` and others


class MembersListing(Protocol):
    def members(self, org: str, *, role: Literal["admin", "member"]) -> list[int]:
        """The account IDs of `org`'s members in `role`, every page of them."""
        ...


class AccountLookup(Protocol):
    def account_id(self, login: str) -> int: ...

    def login(self, account_id: int) -> str: ...
