"""The org in the in-memory GitHub: its plan, as it was given, or none where it can't be seen, and
its settings, changed as GitHub's org update changes them: a setting the org doesn't have, or a
value it can't hold, is refused."""

from collections.abc import Mapping

from pydantic import ValidationError

from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.github.organization.model import ADDRESS, Org
from treepos.github.organization.operations import OrgOperation
from treepos.github.organization.settings import SETTINGS, org_as_read
from treepos.ports.github import ReadError, WriteRefused


class OrgReader:
    def __init__(self, github: MemoryGitHub) -> None:
        self._github = github

    def read(self, org: str) -> Mapping[str, Org]:
        return {ADDRESS: org_as_read(self._github.plan(org), self._github.settings(org))}


class OrgWriter:
    def __init__(self, github: MemoryGitHub) -> None:
        self._github = github

    def run(self, org: str, operation: OrgOperation) -> None:
        try:
            settings = self._github.settings(org)
        except ReadError as error:
            raise WriteRefused(str(error)) from error
        if unknown := sorted(set(operation.changes) - set(SETTINGS)):
            raise WriteRefused(f"an org's {', '.join(unknown)} can't be changed here")
        changed = settings | dict(operation.changes)
        try:
            org_as_read(None, changed)
        except ValidationError as error:
            first = error.errors()[0]
            setting = ".".join(str(part) for part in first["loc"])
            raise WriteRefused(f"the org's {setting}: {first['msg']}") from error
        settings.update(operation.changes)
