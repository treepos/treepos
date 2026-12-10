"""Files in other repos, as GitHub's contents, branches and compare APIs give them."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class FileData:
    """What's at a path in a repo, as GitHub's contents API gives it."""

    kind: str  # GitHub's `type`: `file`, `dir`, `symlink` or `submodule`
    content: bytes | None  # a file's bytes; none for anything else, or a file too big to be sent


class SourceApi(Protocol):
    def file(self, owner: str, repo: str, path: str, *, ref: str) -> FileData:
        """What's at `path` in `owner/repo` at `ref`, a branch or a commit's SHA."""
        ...

    def default_branch(self, owner: str, repo: str) -> str:
        """The name of `owner/repo`'s default branch."""
        ...

    def branches(self, owner: str, repo: str) -> list[str]:
        """Every branch of `owner/repo`, by name, every page of them."""
        ...

    def compare(self, owner: str, repo: str, base: str, head: str) -> str:
        """How `head` stands to `base` in `owner/repo`, as GitHub's compare API says: `ahead`,
        `behind`, `identical` or `diverged`."""
        ...
