"""A team's members and invitations, as GitHub's REST API lists and changes them, read beside the
org's teams and members."""

from dataclasses import dataclass
from typing import Protocol

from treepos.adapters.github_api.api.people import AccountLookup, InvitationData, MembersListing
from treepos.adapters.github_api.api.teams import TeamsListing


@dataclass(frozen=True)
class TeamMemberData:
    """A team's member as GitHub's REST API lists them."""

    account: int
    role: str | None  # GitHub's name for it, where it says
    inherited: bool | None  # whether they're in it only through a child team, where GitHub says


class TeamMembersApi(TeamsListing, MembersListing, AccountLookup, Protocol):
    def team_members(self, org: str, slug: str) -> list[TeamMemberData]:
        """Everyone GitHub lists in the team, its child teams' members too, every page."""
        ...

    def team_invitations(self, org: str, slug: str) -> list[InvitationData]:
        """Every invitation to the org that adds its invitee to the team, every page."""
        ...

    def team_membership_state(self, org: str, slug: str, login: str) -> str | None:
        """`active` or `pending`, GitHub's state for `login` in the team; none if neither."""
        ...

    def set_team_membership(self, org: str, slug: str, login: str) -> None:
        """Add someone to the team as a plain member, or make them one; GitHub invites someone
        not in the org."""
        ...

    def remove_team_membership(self, org: str, slug: str, login: str) -> None: ...
