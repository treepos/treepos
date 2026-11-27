"""The small client protocol the GitHub adapter is written against: only the calls it makes.

githubkit fills it, and is pre-1.0, so the protocol contains it: another client, such as plain
httpx, fills the same protocol without the readers and writers changing. Each call gives GitHub's
data as plain values, and a failure as an `ApiError`.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol


class ApiError(Exception):
    """A call GitHub answered with an error, or that never reached it."""

    def __init__(self, message: str, *, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status  # GitHub's HTTP status; none when the call never got an answer


@dataclass(frozen=True)
class TeamData:
    """A team as GitHub's REST API gives it."""

    id: int
    name: str
    slug: str
    privacy: str
    parent: str | None  # the parent's slug


class TeamsApi(Protocol):
    def teams(self, org: str) -> list[TeamData]:
        """Every team in `org`, every page of them."""
        ...

    def team_id(self, org: str, slug: str) -> int: ...

    def create_team(self, org: str, *, name: str, privacy: str, parent_id: int | None) -> None: ...

    def update_team(self, org: str, slug: str, changes: Mapping[str, object]) -> None:
        """Change a team's `name`, `privacy` or `parent_team_id`, which none clears."""
        ...

    def delete_team(self, org: str, slug: str) -> None: ...
