"""The org's plan in the in-memory GitHub, as it was given, or none where it can't be seen."""

from treepos.adapters.memory_github.store import MemoryGitHub


class PlanReader:
    def __init__(self, github: MemoryGitHub) -> None:
        self._github = github

    def plan(self, org: str) -> str | None:
        return self._github.plan(org)
