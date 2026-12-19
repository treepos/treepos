"""Teams' access to repos in the in-memory GitHub, with GitHub's rules for it.

The rules are the team access contract's (tests/contracts/team_access.py): each managed repo's
teams are listed with their role, but no team holding access only through its parent (unverified);
a grant or a change sets the team's role, on a repo and for a team that are there; and a revoke of
a team with no access leaves it as it was (unverified).
"""

from collections.abc import Callable, Mapping
from typing import assert_never

from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.github.repository.address import at
from treepos.github.repository.model import Repo
from treepos.github.team_access.address import address
from treepos.github.team_access.model import TeamAccess
from treepos.github.team_access.operations import Change, Grant, Revoke, TeamAccessOperation
from treepos.ports.github import ReadError, WriteRefused


class TeamAccessReader:
    def __init__(self, github: MemoryGitHub, managed: Callable[[Repo], bool]) -> None:
        self._github, self._managed = github, managed

    def read(self, org: str) -> Mapping[str, TeamAccess]:
        managed = {at(r.name) for r in self._github.repos(org).values() if self._managed(r)}
        held = self._github.held_team_access(org)
        return {address(a): a for a in held if at(a.repo) in managed}


class TeamAccessWriter:
    def __init__(self, github: MemoryGitHub) -> None:
        self._github = github

    def run(self, org: str, operation: TeamAccessOperation) -> None:
        try:
            repos, teams = self._github.repos(org), self._github.teams(org)
            granted = self._github.team_access(org)
        except ReadError as error:
            raise WriteRefused(str(error)) from error
        repo = next((i for i, r in repos.items() if at(r.name) == at(operation.repo)), None)
        if repo is None:
            raise WriteRefused(f"there's no repo {operation.repo}")
        if operation.team not in teams or (team := teams[operation.team].id) is None:
            raise WriteRefused(f"there's no team {operation.team}")
        match operation:
            case Grant(role=role) | Change(role=role):
                granted[(repo, team)] = role
            case Revoke():
                granted.pop((repo, team), None)
            case _:
                assert_never(operation)
