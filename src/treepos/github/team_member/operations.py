"""What a plan holds for a team member, one operation each, as data.

A change or removal names what its plan saw, `expect`, so apply writes nothing if it's changed.
"""

from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class Add:
    """Someone added to a team, as a plain member."""

    team: str
    account: int


@dataclass(frozen=True)
class Demote:
    """A maintainer made a plain member, as `expect` says they were seen."""

    team: str
    account: int
    expect: Mapping[str, object]


@dataclass(frozen=True)
class Remove:
    team: str
    account: int
    expect: Mapping[str, object]


type TeamMemberOperation = Add | Demote | Remove
