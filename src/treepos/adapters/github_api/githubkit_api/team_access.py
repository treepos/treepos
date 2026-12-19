"""Teams' access to repos, read and changed: the team access protocol over githubkit."""

from treepos.adapters.github_api.api.team_access import TeamRepoData
from treepos.adapters.github_api.api.teams import TeamData
from treepos.adapters.github_api.githubkit_api.shared import SharedClient
from treepos.adapters.github_api.githubkit_api.transport import PER_PAGE, Transport


class TeamAccessClient:
    """Fills `TeamAccessApi`."""

    def __init__(self, transport: Transport) -> None:
        self._t, self._shared = transport, SharedClient(transport)

    def teams(self, org: str) -> list[TeamData]:
        return self._shared.teams(org)

    def team_repos(self, org: str, slug: str) -> list[TeamRepoData]:
        rest = self._t.rest
        listed = self._t.call(
            lambda: list(
                rest.paginate(
                    rest.teams.list_repos_in_org, org=org, team_slug=slug, per_page=PER_PAGE
                )
            )
        )
        return [
            TeamRepoData(repo.id, repo.role_name if isinstance(repo.role_name, str) else None)
            for repo in listed
        ]

    def set_team_repo(self, org: str, slug: str, repo: str, permission: str) -> None:
        teams = self._t.rest.teams
        self._t.call(
            lambda: teams.add_or_update_repo_permissions_in_org(
                org, slug, org, repo, permission=permission
            )
        )

    def remove_team_repo(self, org: str, slug: str, repo: str) -> None:
        teams = self._t.rest.teams
        self._t.call(lambda: teams.remove_repo_in_org(org, slug, org, repo))
