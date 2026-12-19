"""Teams' access to repos, as GitHub's REST API lists and changes it, read beside the org's
teams."""

from dataclasses import dataclass
from typing import Protocol

from treepos.adapters.github_api.api.teams import TeamsListing


@dataclass(frozen=True)
class TeamRepoData:
    """A repo a team has access to, as GitHub's REST API lists it."""

    repo_id: int
    role: str | None  # GitHub's name for the team's role on it, its `role_name`, where it says


class TeamAccessApi(TeamsListing, Protocol):
    def team_repos(self, org: str, slug: str) -> list[TeamRepoData]:
        """Every repo the team has access to, every page."""
        ...

    def set_team_repo(self, org: str, slug: str, repo: str, permission: str) -> None:
        """Give the team `permission` on the org's repo `repo`, as GitHub names it when it's
        written, whether it had access or not."""
        ...

    def remove_team_repo(self, org: str, slug: str, repo: str) -> None: ...
