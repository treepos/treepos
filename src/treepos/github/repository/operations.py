"""What a plan holds for a repo, one operation each, as data.

A repo is named by its name when it's written, as GitHub's API names one; each change expects the
values its plan read, its ID among them, which apply re-checks before writing, so a repo deleted
and made again under the name, or changed since, is left alone. A repo's marks are written as its
custom property values (`property_values.py`).
"""

from collections.abc import Mapping
from dataclasses import dataclass, field

from treepos.github.repository.model import Repo
from treepos.github.repository.repo_id import RepoId, Values


@dataclass(frozen=True)
class CreateRepo:
    repo: Repo  # with no marks: its property values are set in the call that makes it
    properties: Values = field(default_factory=dict[str, str | RepoId])


@dataclass(frozen=True)
class UpdateRepo:
    """A rename, or a change of visibility, topics or provider settings."""

    name: str
    changes: Mapping[str, object]
    expect: Mapping[str, object]


@dataclass(frozen=True)
class SetProperties:
    """A claim, a restore, a handle or an owner changed, or an archived repo nobody declares: the
    repo's marks written anew, as custom property values."""

    name: str
    properties: Values
    expect: Mapping[str, object]


@dataclass(frozen=True)
class ArchiveRepo:
    """A repo nobody declares: archived and marked removed with `properties`, never deleted."""

    name: str
    properties: Values
    expect: Mapping[str, object]


@dataclass(frozen=True)
class RestoreRepo:
    """An archived repo declared again: unarchived, before anything else is written to it."""

    name: str
    expect: Mapping[str, object]


type RepoOperation = CreateRepo | UpdateRepo | SetProperties | ArchiveRepo | RestoreRepo
