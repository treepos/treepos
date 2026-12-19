"""Teams' access to repos, as GitHub's REST API lists and changes it, read beside the org's
teams."""

from dataclasses import dataclass
from typing import Protocol

from treepos.adapters.github_api.api.teams import TeamsListing


@dataclass(frozen=True)
class RepoTeamData:
    """A team with access to a repo, as GitHub's REST API lists it."""

    slug: str
    permission: (
        str  # the team's role on the repo: pull, triage, push, maintain or admin, or another
    )


class TeamAccessApi(TeamsListing, Protocol):
    def repo_teams(self, org: str, repo: str) -> list[RepoTeamData]:
        """Every team given access to the org's repo `repo` itself, every page."""
        ...

    def set_team_repo(self, org: str, slug: str, repo: str, permission: str) -> None:
        """Give the team `permission` on the org's repo `repo`, as GitHub names it when it's
        written, whether it had access or not."""
        ...

    def remove_team_repo(self, org: str, slug: str, repo: str) -> None: ...
