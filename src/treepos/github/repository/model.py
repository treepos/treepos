"""A repo as GitHub keeps it: its name, its visibility and topics, its provider settings, whether
it's archived, its ID once it exists, and its marks, if a tree marks it."""

from dataclasses import dataclass, field
from typing import Literal

from treepos.framework.run import Run
from treepos.github.repository.marks import Marks
from treepos.github.repository.provider import ProviderSettings

type Visibility = Literal["private", "public", "internal"]
MOST_TOPICS = 20  # a repo has, at most


@dataclass(frozen=True)
class Repo:
    name: str
    visibility: Visibility = "private"
    topics: tuple[str, ...] = ()
    archived: bool = False
    id: int | None = None  # GitHub's, once the repo exists
    marks: Marks | None = None
    provider: ProviderSettings = field(default_factory=ProviderSettings)  # none: unset or unread


def managed(repo: Repo, run: Run) -> bool:
    """Whether a live repo is one the tree `run` plans for manages, as its marks say."""
    marks = repo.marks
    return marks is not None and marks.tree == run.tree_id and marks.status == "managed"
