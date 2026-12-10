"""The fake of GitHub's team membership endpoints, over the in-memory GitHub's team members reader
and writer.

It owns a team's member list as GitHub shows it: the org's owners are listed as maintainers,
however the team holds them; someone in the team only through a child team is listed once, as
inherited; and someone only invited is no member, but an invitation to the team.

A team's member list can leave out each member's role, or whether they're inherited
(`omits_from_team_lists`), as a test says.
"""

from collections.abc import Mapping
from dataclasses import replace
from typing import Literal

from tests.support.fake_github_api.shared import INVITED_AS, SharedFake
from treepos.adapters.github_api.api.people import InvitationData
from treepos.adapters.github_api.api.team_members import TeamMemberData
from treepos.adapters.github_api.api.teams import TeamData
from treepos.adapters.memory_github.team_members import TeamMembersReader, TeamMembersWriter
from treepos.adapters.memory_github.teams import TeamsReader
from treepos.github.team.model import Team
from treepos.github.team_member.operations import Add
from treepos.github.team_member.operations import Remove as RemoveFromTeam


class FakeTeamMembersApi:
    def __init__(self, shared: SharedFake) -> None:
        self.shared = shared
        self._unsaid = frozenset[str]()

    def omits_from_team_lists(self, *fields: Literal["role", "inherited"]) -> None:
        """A team's member list leaves out each member's `role`, or whether they're `inherited`,
        the word of who's in the team only through a child."""
        self._unsaid = frozenset(fields)

    def teams(self, org: str) -> list[TeamData]:
        return self.shared.teams(org)

    def members(self, org: str, *, role: Literal["admin", "member"]) -> list[int]:
        return self.shared.members(org, role=role)

    def account_id(self, login: str) -> int:
        return self.shared.account_id(login)

    def login(self, account_id: int) -> str:
        return self.shared.login(account_id)

    def team_members(self, org: str, slug: str) -> list[TeamMemberData]:
        self.shared.call("team_members", org, slug)
        key = self.shared.team(org, slug)
        people, in_teams = (
            self.shared.org_members(org),
            TeamMembersReader(self.shared.github).read(org).values(),
        )
        below = _descendants(TeamsReader(self.shared.github).read(org), key)
        direct = {m.account: m.role for m in in_teams if m.team == key}
        through_a_child = {
            m.account for m in in_teams if m.team in below and m.account not in direct
        }
        listed = [
            TeamMemberData(
                account,
                "maintainer" if role == "maintainer" or people[account].role == "owner" else role,
                inherited=False,
            )
            for account, role in direct.items()
            if not people[account].pending  # only invited: an invitation, not a member
        ] + [
            TeamMemberData(account, "member", inherited=True)
            for account in sorted(through_a_child)
            if not people[account].pending
        ]
        return [
            replace(
                each,
                role=None if "role" in self._unsaid else each.role,
                inherited=None if "inherited" in self._unsaid else each.inherited,
            )
            for each in listed
        ]

    def team_invitations(self, org: str, slug: str) -> list[InvitationData]:
        self.shared.call("team_invitations", org, slug)
        key = self.shared.team(org, slug)
        people = self.shared.org_members(org)
        pending = [
            InvitationData(self.shared.named(m.account), INVITED_AS[people[m.account].role])
            for m in TeamMembersReader(self.shared.github).read(org).values()
            if m.team == key and people[m.account].pending
        ]
        return pending + self.shared.invitations_also(org, key)

    def team_membership_state(self, org: str, slug: str, login: str) -> str | None:
        self.shared.call("team_membership_state", org, slug, login)
        key = self.shared.team(org, slug)
        account = self.shared.account_id(login)
        in_team = any(
            m.team == key and m.account == account
            for m in TeamMembersReader(self.shared.github).read(org).values()
        )
        if not in_team:
            return None
        return "pending" if self.shared.org_members(org)[account].pending else "active"

    def set_team_membership(self, org: str, slug: str, login: str) -> None:
        self.shared.call_writing("set_team_membership", org, slug, login)
        key, account = self.shared.team(org, slug), self.shared.account_id(login)
        self.shared.write(lambda: TeamMembersWriter(self.shared.github).run(org, Add(key, account)))

    def remove_team_membership(self, org: str, slug: str, login: str) -> None:
        self.shared.call_writing("remove_team_membership", org, slug, login)
        key, account = self.shared.team(org, slug), self.shared.account_id(login)
        self.shared.write(
            lambda: TeamMembersWriter(self.shared.github).run(
                org, RemoveFromTeam(key, account, expect={})
            )
        )


def _descendants(teams: Mapping[str, Team], key: str) -> set[str]:
    children = {k for k, team in teams.items() if team.parent == key}
    return children.union(*(_descendants(teams, child) for child in children))
