"""The in-memory GitHub's store: each org's objects, and the IDs GitHub would give them."""

from collections.abc import Iterable
from dataclasses import replace
from itertools import count

from treepos.github.team.model import Team
from treepos.ports.github import ReadError


class MemoryGitHub:
    def __init__(self, orgs: Iterable[str]) -> None:
        self._teams: dict[str, dict[str, Team]] = {org: {} for org in orgs}
        self._ids = count(1)

    @property
    def orgs(self) -> tuple[str, ...]:
        return tuple(self._teams)

    def teams(self, org: str) -> dict[str, Team]:
        """The org's teams by slug, for its readers and writers to change."""
        if org not in self._teams:
            raise ReadError(f"there's no org {org}")
        return self._teams[org]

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
