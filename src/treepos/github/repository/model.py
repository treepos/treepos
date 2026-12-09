"""A repo as GitHub keeps it: its name, its visibility and topics, its provider settings, whether
it's archived, its ID once it exists, and its marks, if a tree marks it.

A live repo carries the ID of the tree that reads it too, whose marks are its own, and a declared
one its former names, which a rename may come from. GitHub keeps neither.
"""

from dataclasses import dataclass, field
from typing import Literal

from treepos.github.repository.marks import Marks
from treepos.github.repository.provider import ProviderSettings

type Visibility = Literal["private", "public", "internal"]


@dataclass(frozen=True)
class Repo:
    name: str
    visibility: Visibility = "private"
    topics: tuple[str, ...] = ()
    archived: bool = False
    id: int | None = None  # GitHub's, once the repo exists
    marks: Marks | None = None
    previously: tuple[str, ...] = ()  # a declared repo's former names, which it's renamed from
    read_by: str | None = None  # the ID of the tree that reads it, if it's live
    provider: ProviderSettings = field(default_factory=ProviderSettings)  # none: unset or unread


def managed(repo: Repo) -> bool:
    """Whether a live repo is one the tree that reads it manages, as its marks say."""
    return managed_by(repo, repo.read_by)


def managed_by(repo: Repo, tree: str | None) -> bool:
    """Whether a live repo is one the tree whose ID is `tree` manages, as its marks say."""
    marks = repo.marks
    return marks is not None and marks.tree == tree and marks.status == "managed"
