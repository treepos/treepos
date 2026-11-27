"""The in-memory GitHub's store: each org's teams and members, and the IDs GitHub would give."""

from collections.abc import Iterable
from dataclasses import replace
from itertools import count

from treepos.github.org_member.model import OrgMember
from treepos.github.team.model import Team
from treepos.ports.github import ReadError


class MemoryGitHub:
    def __init__(self, orgs: Iterable[str]) -> None:
        self._teams: dict[str, dict[str, Team]] = {org: {} for org in orgs}
        self._members: dict[str, dict[int, OrgMember]] = {org: {} for org in self._teams}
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
