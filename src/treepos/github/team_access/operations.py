"""What a plan holds for a team's access to a repo, one operation each, as data.

A change or removal names what its plan saw, `expect`, so nothing is written if it's changed.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from treepos.github.team_access.model import Role


@dataclass(frozen=True)
class Grant:
    """A team given a role on a repo it has no access to."""

    repo: str
    team: str
    role: Role


@dataclass(frozen=True)
class Change:
    """A team's role on a repo changed, from what `expect` says it was seen holding."""

    repo: str
    team: str
    role: Role
    expect: Mapping[str, object]


@dataclass(frozen=True)
class Revoke:
    repo: str
    team: str
    expect: Mapping[str, object]


type TeamAccessOperation = Grant | Change | Revoke
