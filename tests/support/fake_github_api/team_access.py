"""The fake of GitHub's team repository endpoints, over the in-memory GitHub's team access reader
and writer.

It owns how GitHub's REST API shows and takes a team's access: a repo's teams listed by slug, each
with its role by the name GitHub takes for it, its `permission`, `pull` for read and `push` for
write, as a role is written, any other a 422; and a team or repo that isn't there a 404. A team's
role can be listed as another name (`lists_role_as`), as a test says.
"""

from tests.support.api_errors import not_found, unprocessable
from tests.support.fake_github_api.shared import SharedFake
from treepos.adapters.github_api.api.team_access import RepoTeamData
from treepos.adapters.github_api.api.teams import TeamData
from treepos.adapters.memory_github.team_access import TeamAccessWriter
from treepos.github.repository.address import at
from treepos.github.team_access.model import ROLES, Role
from treepos.github.team_access.operations import Grant, Revoke

NAMED: dict[Role, str] = {
    role: {"read": "pull", "write": "push"}.get(role, role) for role in ROLES
}  # the name GitHub takes for each role
TAKEN: dict[str, Role] = {name: role for role, name in NAMED.items()}


class FakeTeamAccessApi:
    def __init__(self, shared: SharedFake) -> None:
        self.shared = shared
        self._roles_as = dict[tuple[str, str, str], str]()

    def lists_role_as(self, org: str, team: str, repo: str, role: str) -> None:
        """GitHub lists the team treepos knows as `team` on repo `repo` with this role instead."""
        self._roles_as[(org, team, at(repo))] = role

    def teams(self, org: str) -> list[TeamData]:
        return self.shared.teams(org)

    def repo_teams(self, org: str, repo: str) -> list[RepoTeamData]:
        self.shared.call("repo_teams", org, repo)
        self._repo(org, repo)
        return [
            RepoTeamData(
                self.shared.slug(org, a.team),
                self._roles_as.get((org, a.team, at(repo)), NAMED[a.role]),
            )
            for a in self.shared.github.held_team_access(org)
            if at(a.repo) == at(repo)
        ]

    def set_team_repo(self, org: str, slug: str, repo: str, permission: str) -> None:
        self.shared.call_writing("set_team_repo", org, slug, repo, permission)
        key = self._known(org, slug, repo)
        if permission not in TAKEN:
            raise unprocessable(f"{permission} isn't a role")
        writer = TeamAccessWriter(self.shared.github)
        self.shared.write(lambda: writer.run(org, Grant(repo, key, TAKEN[permission])))

    def remove_team_repo(self, org: str, slug: str, repo: str) -> None:
        self.shared.call_writing("remove_team_repo", org, slug, repo)
        key = self._known(org, slug, repo)
        writer = TeamAccessWriter(self.shared.github)
        self.shared.write(lambda: writer.run(org, Revoke(repo, key, expect={})))

    def _known(self, org: str, slug: str, repo: str) -> str:
        """The key of the team GitHub gave `slug`, or a 404 where it or the repo isn't there."""
        key = self.shared.team(org, slug)
        self._repo(org, repo)
        return key

    def _repo(self, org: str, repo: str) -> None:
        """A 404 where the org or its repo `repo` isn't there."""
        self.shared.known(org)
        if not any(at(r.name) == at(repo) for r in self.shared.github.repos(org).values()):
            raise not_found()
