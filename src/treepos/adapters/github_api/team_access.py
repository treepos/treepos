"""Teams' access to repos over GitHub's API: each team's access to each managed repo read into the
model, and each operation written.

Each repo the tree manages is listed with the teams given access to it, each with its role,
`permission`, by the name GitHub takes for it (unverified); the org's repos are listed once, kept
until a repo is written (`AloneReads`). A team's own list of repos is never read, as GitHub lists in
it each repo the team only inherits access to from its parent, which treepos can neither give nor
take away, while a repo's list holds only the teams given access to it (unverified). A role listed
by any other name, such as a custom role's own, can't be read as the model, so it's a `ReadError`,
and so is a team GitHub lists that it doesn't list in the org, and any call failing, never a team
with no access (I6).

Each team is known by the slug treepos derives from its name, and named to GitHub by the slug
GitHub gave it, which a write reads first. A role is written by the name GitHub takes for it, `pull`
for read and `push` for write. A grant and a change are one call, which sets the team's role
whether it had access or not. A write is made as `writing.py` says, a refusal naming the access.
"""

from collections.abc import Callable, Mapping
from typing import assert_never

from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.api.team_access import RepoTeamData, TeamAccessApi
from treepos.adapters.github_api.repos import AloneReads
from treepos.adapters.github_api.team_names import TeamsClash, by_name
from treepos.adapters.github_api.writing import gone, write
from treepos.github.repository.model import Repo
from treepos.github.team_access.address import address
from treepos.github.team_access.model import ROLES, Role, TeamAccess
from treepos.github.team_access.operations import Change, Grant, Revoke, TeamAccessOperation
from treepos.ports.github import ReadError, WriteRefused

WRITTEN_AS: Mapping[Role, str] = {"read": "pull", "write": "push"}  # the rest by their own names
READ_AS: Mapping[str, Role] = {WRITTEN_AS.get(role, role): role for role in ROLES}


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
            managed = [r.name for r in listed if self._managed(r)]
            named = {team.slug: at for at, team in by_name(self._api.teams(org)).items()}
            granted = [
                _access(org, repo, named, each)
                for repo in managed
                for each in self._api.repo_teams(org, repo)
            ]
        except (ApiError, TeamsClash) as error:
            raise ReadError(f"{org}'s teams' access to repos can't be read: {error}") from error
        return {address(access): access for access in granted}


def _access(org: str, repo: str, named: Mapping[str, str], each: RepoTeamData) -> TeamAccess:
    """The access GitHub lists `each` with on the repo, its team by the name treepos knows it by."""
    if (team := named.get(each.slug)) is None:
        raise ReadError(f"{org}'s repo {repo} lists team {each.slug}, which the org doesn't")
    if (role := READ_AS.get(each.permission)) is None:
        problem = (
            f"{org}'s team {team} holds a role on a repo treepos can't read: {each.permission}"
        )
        raise ReadError(problem)
    return TeamAccess(repo, team, role)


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
