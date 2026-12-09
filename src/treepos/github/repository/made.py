"""The repos a writer has made, each with the ID GitHub gave it, so marks whose owner the plan makes
can name it. The ID is the one the create answered with, never one looked up by name, so it's always
the repo this run made."""

from dataclasses import replace

from treepos.github.repository.address import at
from treepos.github.repository.marks import Marks
from treepos.ports.github import WriteRefused


class Made:
    def __init__(self) -> None:
        self._ids: dict[tuple[str, str], int] = {}

    def add(self, org: str, name: str, repo_id: int) -> None:
        self._ids[org, at(name)] = repo_id

    def owned(self, org: str, marks: Marks) -> Marks:
        """`marks` with their owner's ID, or a `WriteRefused` if this writer didn't make it."""
        if marks.owner is not None:
            return marks
        repo_id = self._ids.get((org, at(marks.owner_name or "")))
        if repo_id is None:
            raise WriteRefused(f"its owner, repo {marks.owner_name}, wasn't made by this run")
        return replace(marks, owner=str(repo_id))
