"""An owner the plan makes: a repo whose file declares repos, made in the same run as they are, so
it has no ID when the plan is made, which their marks name it by.

Such marks have no owner, and name it (`marks.py`). Here is what follows from that: the plan writes
their owner as null, beside the owner's name, and reads that back; each operation that writes them
waits for the owner's create; and a writer fills in the ID the create answered with, never one
looked up by name, so it's always the repo this run made.
"""

from collections.abc import Callable
from dataclasses import replace

from treepos.core.json import JSON
from treepos.framework.object_type import Key
from treepos.framework.plan_error import PlanError
from treepos.github.repository.address import at
from treepos.github.repository.marks import ORG, Marks
from treepos.github.repository.type_name import TYPE_NAME
from treepos.ports.github import WriteRefused


def waits_for(marks: Marks) -> tuple[Key, ...]:
    """The create of the owner `marks` name, if the plan makes it."""
    if marks.owner is not None or marks.owner_name is None:
        return ()
    return ((TYPE_NAME, at(marks.owner_name)),)


def written(marks: Marks) -> dict[str, JSON]:
    """`marks` as the plan writes them: GitHub's values, the owner's null if it's to be made."""
    if marks.owner is None:
        return {**replace(marks, owner=ORG).values(), "treepos_owner": None}
    return dict(marks.values())


def read(values: JSON, owner: JSON, parse: Callable[[JSON], Marks]) -> Marks:
    """The marks a plan wrote, as `written` writes them, beside the owner's name, if any; `parse`
    reads GitHub's values."""
    if owner is not None and (not isinstance(owner, str) or not owner):
        raise PlanError(f"a repo's owner is a repo's name, not {owner!r}")
    if not isinstance(values, dict) or values.get("treepos_owner", "") is not None:
        return replace(parse(values), owner_name=owner)
    if owner is None:
        raise PlanError("a repo's marks have no owner, and it names none")
    return replace(parse({**values, "treepos_owner": ORG}), owner=None, owner_name=owner)


class Made:
    """The repos a writer has made, each with the ID GitHub gave it."""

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
