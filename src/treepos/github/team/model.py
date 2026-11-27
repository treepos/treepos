"""A GitHub team as GitHub keeps it: its name, privacy, parent and ID."""

from dataclasses import dataclass
from typing import Literal

from treepos.github.team.slug import slug

type Privacy = Literal["secret", "closed"]


@dataclass(frozen=True)
class Team:
    name: str
    privacy: Privacy
    parent: str | None = None  # the parent team's slug
    id: int | None = None  # GitHub's, once the team exists

    @property
    def slug(self) -> str:
        """What GitHub tells teams apart by, and what the API names a team with."""
        return slug(self.name)
