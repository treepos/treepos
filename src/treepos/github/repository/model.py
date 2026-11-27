"""A repo as GitHub keeps it: its name, its visibility and topics, whether it's archived, its ID
once it exists, and its marks, if a tree marks it."""

from dataclasses import dataclass
from typing import Literal

from treepos.github.repository.marks import Marks

type Visibility = Literal["private", "public", "internal"]


@dataclass(frozen=True)
class Repo:
    name: str
    visibility: Visibility = "private"
    topics: tuple[str, ...] = ()
    archived: bool = False
    id: int | None = None  # GitHub's, once the repo exists
    marks: Marks | None = None
