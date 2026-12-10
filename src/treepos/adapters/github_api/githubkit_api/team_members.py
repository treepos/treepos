"""A team's members and invitations, read and changed: the team members protocol over githubkit."""

from typing import Literal

from treepos.adapters.github_api.api.people import InvitationData
from treepos.adapters.github_api.api.team_members import TeamMemberData
from treepos.adapters.github_api.api.teams import TeamData
from treepos.adapters.github_api.githubkit_api.shared import SharedClient
from treepos.adapters.github_api.githubkit_api.transport import PER_PAGE, Transport


class TeamMembersClient:
    """Fills `TeamMembersApi`."""

    def __init__(self, transport: Transport) -> None:
        self._t, self._shared = transport, SharedClient(transport)

    def teams(self, org: str) -> list[TeamData]:
        return self._shared.teams(org)

    def members(self, org: str, *, role: Literal["admin", "member"]) -> list[int]:
        return self._shared.members(org, role=role)

    def account_id(self, login: str) -> int:
        return self._shared.account_id(login)

    def login(self, account_id: int) -> str:
        return self._shared.login(account_id)

    def team_members(self, org: str, slug: str) -> list[TeamMemberData]:
        rest = self._t.rest
        listed = self._t.call(
            lambda: list(
                rest.paginate(
                    rest.teams.list_members_in_org, org=org, team_slug=slug, per_page=PER_PAGE
                )
            )
        )
        return [
            TeamMemberData(
                user.id,
                user.role if isinstance(user.role, str) else None,
                user.inherited if isinstance(user.inherited, bool) else None,
            )
            for user in listed
        ]

    def team_invitations(self, org: str, slug: str) -> list[InvitationData]:
        rest = self._t.rest
        listed = self._t.call(
            lambda: list(
                rest.paginate(
                    rest.teams.list_pending_invitations_in_org,
                    org=org,
                    team_slug=slug,
                    per_page=PER_PAGE,
                )
            )
        )
        return [InvitationData(each.login, each.role) for each in listed]

    def team_membership_state(self, org: str, slug: str, login: str) -> str | None:
        teams = self._t.rest.teams
        return self._shared.membership_state(
            f"{login}'s membership of {org}'s team {slug}",
            lambda: teams.get_membership_for_user_in_org(org, slug, login).json(),
        )

    def set_team_membership(self, org: str, slug: str, login: str) -> None:
        teams = self._t.rest.teams
        self._t.call(
            lambda: teams.add_or_update_membership_for_user_in_org(org, slug, login, role="member")
        )

    def remove_team_membership(self, org: str, slug: str, login: str) -> None:
        teams = self._t.rest.teams
        self._t.call(lambda: teams.remove_membership_for_user_in_org(org, slug, login))
