"""An org's repos, as GitHub's REST API lists, reads and changes them."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Protocol

from treepos.github.repository.model import Visibility


@dataclass(frozen=True)
class RepoData:
    """A repo as GitHub's REST API gives it: in its org's listing, with the provider settings the
    listing holds, or read by its name, with every provider setting and its custom properties."""

    id: int
    name: str
    visibility: str
    topics: tuple[str, ...]
    archived: bool
    settings: Mapping[str, object] = field(default_factory=dict[str, object])
    # Each custom property it has a value of, a multi-select's as a tuple; none where the answer
    # doesn't give them, as the org's listing never does.
    properties: Mapping[str, str | tuple[str, ...]] | None = None


class ReposApi(Protocol):
    def repos(self, org: str) -> list[RepoData]:
        """Every repo in `org`, every page of them."""
        ...

    def property_values(self, org: str) -> dict[int, dict[str, str | tuple[str, ...]]]:
        """Each repo's custom property values, by its ID, every page of them: a multi-select's as
        a tuple, and a property with no value left out."""
        ...

    def repo(self, org: str, name: str) -> RepoData:
        """A repo read by its name: every provider setting, which the org's listing doesn't all
        hold, and its custom properties; and a new repo, which the listing can show only some
        moments on."""
        ...

    def create_repo(
        self, org: str, *, name: str, visibility: Visibility, properties: Mapping[str, str]
    ) -> int:
        """Make a repo: the ID GitHub gives it."""
        ...

    def update_repo(self, org: str, name: str, changes: Mapping[str, object]) -> None:
        """Change a repo's `name`, `visibility`, `archived` or provider settings."""
        ...

    def set_topics(self, org: str, name: str, topics: tuple[str, ...]) -> None: ...

    def set_properties(self, org: str, name: str, values: Mapping[str, str]) -> None: ...
