"""The in-memory GitHub's store: each org's teams, members and team members, and the IDs GitHub
would give. A team keeps its members by its ID, so a renamed team keeps them and a deleted one's
are gone; someone who leaves the org leaves its teams."""

from collections.abc import Iterable
from dataclasses import replace
from itertools import count

from treepos.github.org_member.model import OrgMember
from treepos.github.team.model import Team
from treepos.github.team_member.model import Role as TeamRole
from treepos.github.team_member.model import TeamMember
from treepos.ports.github import ReadError


class MemoryGitHub:
    def __init__(self, orgs: Iterable[str]) -> None:
        self._teams: dict[str, dict[str, Team]] = {org: {} for org in orgs}
        self._members: dict[str, dict[int, OrgMember]] = {org: {} for org in self._teams}
        self._in_teams: dict[str, dict[tuple[int, int], TeamRole]] = {o: {} for o in self._teams}
        self._ids = count(1)

    @property
    def orgs(self) -> tuple[str, ...]:
        return tuple(self._teams)

    def teams(self, org: str) -> dict[str, Team]:
        """The org's teams by slug, for its readers and writers to change."""
        if org not in self._teams:
            raise ReadError(f"there's no org {org}")
        return self._teams[org]

    def members(self, org: str) -> dict[int, OrgMember]:
        """The org's members and invitees by account ID, for its readers and writers to change."""
        if org not in self._members:
            raise ReadError(f"there's no org {org}")
        return self._members[org]

    def seed_members(self, org: str, members: Iterable[OrgMember]) -> None:
        """Start the org with these members and invitees, as if added earlier; an account twice is
        a mistake in the test, so it's refused."""
        seeded = self.members(org)
        for member in members:
            if member.account in seeded:
                raise ValueError(f"account {member.account} is seeded twice")
            seeded[member.account] = member

    def remove_member(self, org: str, account: int) -> None:
        """Account `account` out of the org, or its invitation cancelled, and out of its teams."""
        del self.members(org)[account]
        memberships = self._in_teams[org]
        for key in [key for key in memberships if key[1] == account]:
            del memberships[key]

    def team_members(self, org: str) -> dict[tuple[int, int], TeamRole]:
        """Each team's members, by team ID and account ID, for its readers and writers to change.
        A deleted team's are kept, but no team has its ID."""
        self.members(org)  # an org there's none of is a read error
        return self._in_teams[org]

    def seed_team_members(self, org: str, members: Iterable[TeamMember]) -> None:
        """Start the org's teams with these members, as if added earlier; one in no team, not in
        the org, or in a team twice, is a mistake in the test, so it's refused."""
        teams, in_org = self.teams(org), self.members(org)
        for member in members:
            if member.team not in teams:
                raise ValueError(f"account {member.account}'s team {member.team} isn't there")
            if member.account not in in_org:
                raise ValueError(f"account {member.account} is in team {member.team}, not the org")
            team_id = teams[member.team].id
            assert team_id is not None  # every team the store holds has one
            if (team_id, member.account) in self._in_teams[org]:
                raise ValueError(f"account {member.account} is in team {member.team} twice")
            self._in_teams[org][(team_id, member.account)] = member.role

    def accept(self, org: str, account: int) -> None:
        """Account `account` accepts its invitation, as only they can."""
        members = self.members(org)
        members[account] = replace(members[account], pending=False)

    def new_id(self) -> int:
        return next(self._ids)

    def seed_teams(self, org: str, teams: Iterable[Team]) -> None:
        """Start the org with these teams, as if made earlier, each given an ID. A starting state
        GitHub couldn't hold is a mistake in the test, so it's refused."""
        seeded = self.teams(org)
        for team in teams:
            if team.slug in seeded:
                raise ValueError(f"two seeded teams have the slug {team.slug}")
            seeded[team.slug] = replace(team, id=self.new_id())
        for team in seeded.values():
            if team.parent is not None and team.parent not in seeded:
                raise ValueError(f"{team.name} has no parent team {team.parent}")
