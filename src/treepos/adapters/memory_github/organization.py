"""The org in the in-memory GitHub: its plan, as it was given, or none where it can't be seen.
No org setting is written yet, so its writer runs nothing."""

from collections.abc import Mapping
from typing import assert_never

from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.github.organization.model import ADDRESS, Org
from treepos.github.organization.operations import OrgOperation


class OrgReader:
    def __init__(self, github: MemoryGitHub) -> None:
        self._github = github

    def read(self, org: str) -> Mapping[str, Org]:
        return {ADDRESS: Org(plan=self._github.plan(org))}


class OrgWriter:
    def run(self, org: str, operation: OrgOperation) -> None:
        assert_never(operation)
