"""A repo as GitHub keeps it: its name, its visibility and topics, its provider settings, whether
it's archived, its ID once it exists, and its marks, if it has any."""

from dataclasses import dataclass, field
from typing import Literal

from treepos.framework.run import Run
from treepos.github.repository.marks import Marks
from treepos.github.repository.provider import ProviderSettings
from treepos.github.values.marks import MANAGED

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
    """Whether a live repo is managed, as its marks say."""
    return repo.marks is not None and repo.marks.status == MANAGED
