"""Teams' access to repos over GitHub's API: each team's access to each managed repo read into the
model, and each operation written.

Each team is listed with the repos it has access to, each with its role, `role_name`, by the name
GitHub reads it with (unverified); only the repos the tree manages are kept, matched by ID, the
org's repos listed once, kept until a repo is written (`AloneReads`). A role that isn't one of
GitHub's own, such as a custom role, or one GitHub doesn't give, can't be read as the model, so
it's a `ReadError`, and so is any call failing, never a team with no access (I6).

Each team is known by the slug treepos derives from its name, and named to GitHub by the slug
GitHub gave it, which a write reads first. A role is written by the name GitHub takes for it, `pull`
for read and `push` for write. A grant and a change are one call, which sets the team's role
whether it had access or not. A write is made as `writing.py` says, a refusal naming the access.
"""

from collections.abc import Callable, Mapping
from typing import assert_never

from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.api.team_access import TeamAccessApi
from treepos.adapters.github_api.repos import AloneReads
from treepos.adapters.github_api.team_names import TeamsClash, by_name
from treepos.adapters.github_api.writing import gone, write
from treepos.github.repository.model import Repo
from treepos.github.team_access.address import address
from treepos.github.team_access.model import ROLES, Role, TeamAccess
from treepos.github.team_access.operations import Change, Grant, Revoke, TeamAccessOperation
from treepos.ports.github import ReadError, WriteRefused

WRITTEN_AS: Mapping[Role, str] = {"read": "pull", "write": "push"}  # the rest by their own names


class TeamAccessReader:
    def __init__(
        self,
        api: TeamAccessApi,
        repos: Callable[[str], Mapping[str, Repo]],
        managed: Callable[[Repo], bool],
        alone: AloneReads,
    ) -> None:
        self._api, self._repos, self._managed, self._alone = api, repos, managed, alone

    def read(self, org: str) -> Mapping[str, TeamAccess]:
        try:
            listed = self._alone.listed(self._repos, org).values()
            managed = {r.id: r.name for r in listed if self._managed(r)}
            granted = [
                TeamAccess(managed[each.repo_id], at, _role(org, at, each.role))
                for at, team in by_name(self._api.teams(org)).items()
                for each in self._api.team_repos(org, team.slug)
                if each.repo_id in managed
            ]
        except (ApiError, TeamsClash) as error:
            raise ReadError(f"{org}'s teams' access to repos can't be read: {error}") from error
        return {address(access): access for access in granted}


def _role(org: str, team: str, role: str | None) -> Role:
    for each in ROLES:
        if role == each:
            return each
    raise ReadError(f"{org}'s team {team} holds a role on a repo treepos can't read: {role}")


class TeamAccessWriter:
    def __init__(self, api: TeamAccessApi) -> None:
        self._api = api

    def run(self, org: str, operation: TeamAccessOperation) -> None:
        what = f"team {operation.team}'s access to {org}'s repo {operation.repo}"
        team = self._named(org, operation, what)
        repo = operation.repo
        match operation:
            case Grant(role=role) | Change(role=role):
                permission = WRITTEN_AS.get(role, role)
                write(what, lambda: self._api.set_team_repo(org, team, repo, permission))
            case Revoke():
                write(what, lambda: self._api.remove_team_repo(org, team, repo), done=gone)
            case _:
                assert_never(operation)

    def _named(self, org: str, operation: TeamAccessOperation, what: str) -> str:
        """The slug GitHub gave the team treepos knows as the operation's."""
        try:
            teams = by_name(self._api.teams(org))
        except (ApiError, TeamsClash) as error:
            raise WriteRefused(f"{what}: {error}") from error
        if (found := teams.get(operation.team)) is None:
            raise WriteRefused(f"there's no team {operation.team} in {org}")
        return found.slug
