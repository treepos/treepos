"""What a plan holds for a repo, one operation each, as data.

A repo is named by its name when it's written, as GitHub's API names one; each change expects the
values its plan read, its ID among them, which apply re-checks before writing, so a repo deleted
and made again under the name, or changed since, is left alone.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from treepos.github.repository.marks import Marks
from treepos.github.repository.model import Repo


@dataclass(frozen=True)
class CreateRepo:
    repo: Repo  # with its marks, set in the call that makes it


@dataclass(frozen=True)
class UpdateRepo:
    """A rename, or a change of visibility, topics or provider settings."""

    name: str
    changes: Mapping[str, object]
    expect: Mapping[str, object]


@dataclass(frozen=True)
class SetMarks:
    """A claim, a restore or a handle or node changed, or an archived repo nobody declares: the
    repo marked anew."""

    name: str
    marks: Marks
    expect: Mapping[str, object]


@dataclass(frozen=True)
class ArchiveRepo:
    """A repo nobody declares, or one a replacement leaves: archived and marked removed with
    `marks`, never deleted."""

    name: str
    marks: Marks
    expect: Mapping[str, object]


@dataclass(frozen=True)
class RestoreRepo:
    """An archived repo declared again: unarchived, before anything else is written to it."""

    name: str
    expect: Mapping[str, object]


type RepoOperation = CreateRepo | UpdateRepo | SetMarks | ArchiveRepo | RestoreRepo
