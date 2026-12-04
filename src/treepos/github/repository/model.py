"""A repo as GitHub keeps it: its name, its visibility and topics, its provider settings, whether
it's archived, its ID once it exists, and its marks, if a tree marks it.

A repo a tree reads or declares carries that tree's `Placing`: which marks are the tree's, and how
the tree marks one it removes that it never marked. A declared one carries its former names too,
which a rename may come from. GitHub keeps neither.
"""

from dataclasses import dataclass, field
from typing import Literal

from treepos.github.repository.marks import Marks
from treepos.github.repository.provider import ProviderSettings

type Visibility = Literal["private", "public", "internal"]


@dataclass(frozen=True)
class Placing:
    tree: str  # the tree's ID: marks naming it are the tree's
    org_node: (
        str  # the node ID of its org's object, which a repo the tree never marked is removed under
    )


@dataclass(frozen=True)
class Repo:
    name: str
    visibility: Visibility = "private"
    topics: tuple[str, ...] = ()
    archived: bool = False
    id: int | None = None  # GitHub's, once the repo exists
    marks: Marks | None = None
    previously: tuple[str, ...] = ()  # a declared repo's former names, which it's renamed from
    placing: Placing | None = None  # the tree that reads or declares it, if one does
    provider: ProviderSettings = field(default_factory=ProviderSettings)  # none: unset or unread
