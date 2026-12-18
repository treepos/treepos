"""What a plan holds for a team: one operation each, as data.

Each operation names the live values its plan read, `expect`, so they can be re-read and nothing is
written if they've changed since.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from treepos.github.team.model import Team


@dataclass(frozen=True)
class CreateTeam:
    team: Team


@dataclass(frozen=True)
class UpdateTeam:
    slug: str  # the live team's, which a rename changes
    changes: Mapping[str, object]
    expect: Mapping[str, object]


@dataclass(frozen=True)
class DeleteTeam:
    slug: str
    expect: Mapping[str, object]


type TeamOperation = CreateTeam | UpdateTeam | DeleteTeam
