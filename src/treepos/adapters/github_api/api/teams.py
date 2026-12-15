"""An org's teams, as GitHub's REST API lists and changes them."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol

from treepos.github.team.model import Privacy


@dataclass(frozen=True)
class TeamData:
    """A team as GitHub's REST API gives it."""

    id: int
    name: str
    slug: str
    privacy: str
    parent: str | None  # the parent's name
    description: str | None = None  # GitHub's null where it's empty
    notification_setting: str | None = None


class TeamsListing(Protocol):
    def teams(self, org: str) -> list[TeamData]:
        """Every team in `org`, every page of them."""
        ...


class TeamsApi(TeamsListing, Protocol):
    def create_team(
        self,
        org: str,
        *,
        name: str,
        privacy: Privacy,
        parent_id: int | None,
        provider: Mapping[str, object] | None = None,
    ) -> None:
        """Make a team, with any provider settings, its `description` and `notification_setting`."""
        ...

    def update_team(self, org: str, slug: str, changes: Mapping[str, object]) -> None:
        """Change a team's `name`, `privacy`, `parent_team_id`, which none clears, or provider
        settings."""
        ...

    def delete_team(self, org: str, slug: str) -> None: ...
