"""An owner the plan makes: a repo whose file declares repos, made in the same run as they are, so
it has no ID when the plan is made, which their marks name it by.

Such marks name a pending owner (`owner.py`). Here is what follows from that: the plan writes
their owner as null, beside the owner's name, and reads that back; each operation that writes them
waits for the owner's create; and a writer fills in the ID the create answered with, never one
looked up by name, so it's always the repo this run made.
"""

from collections.abc import Callable, Mapping
from dataclasses import replace

from treepos.core.json import JSON
from treepos.framework.object_type import Key
from treepos.framework.plan_error import PlanError
from treepos.github.repository.address import at
from treepos.github.repository.marks import Marks
from treepos.github.repository.owner import ORG, OrgOwner, PendingOwner, RepoOwner, made, value_of
from treepos.github.type_names import REPOSITORY as TYPE_NAME
from treepos.github.values.marks import OWNER


def waits_for(marks: Marks) -> tuple[Key, ...]:
    """The create of the owner `marks` name, if the plan makes it."""
    if not isinstance(marks.owner, PendingOwner):
        return ()
    return ((TYPE_NAME, at(marks.owner.name)),)


def written(marks: Marks) -> dict[str, JSON]:
    """`marks` as the plan writes them: GitHub's values, the owner's null if it's to be made."""
    if isinstance(marks.owner, PendingOwner):
        return {**replace(marks, owner=ORG).values(), OWNER: None}
    return dict(marks.values())


def read(values: JSON, owner: JSON, parse: Callable[[JSON], Marks]) -> Marks:
    """The marks a plan wrote, as `written` writes them, beside the owner's name, if any; `parse`
    reads GitHub's values."""
    if owner is not None and (not isinstance(owner, str) or not owner):
        raise PlanError(f"a repo's owner is a repo's name, not {owner!r}")
    if not isinstance(values, dict) or values.get(OWNER, "") is not None:
        marks = parse(values)
        if isinstance(marks.owner, OrgOwner) and owner is not None:
            raise PlanError(
                f"a repo's marks say the org owns it, so it names no repo as its owner, not"
                f" {owner!r}"
            )
        if isinstance(marks.owner, RepoOwner) and owner is not None:
            return replace(marks, owner=replace(marks.owner, name=owner))
        return marks
    if owner is None:
        raise PlanError("a repo's marks have no owner, and it names none")
    return replace(parse({**values, OWNER: value_of(ORG)}), owner=PendingOwner(owner))


class OwnerUnknown(Exception):
    """Why a repo's marks can't be written: their owner has no ID to name it by."""


def owned(marks: Marks, made_here: Mapping[str, int]) -> Marks:
    """`marks`, to be written, with their owner's ID, where this run makes the owner: `made_here`
    is the ID of each repo the writer made in their org, by its address (`address.at`). An
    `OwnerUnknown` where the owner isn't worked out, or the writer didn't make it."""
    if marks.owner is None:
        raise OwnerUnknown(f"repo {marks.handle}'s owner isn't worked out")
    if not isinstance(marks.owner, PendingOwner):
        return marks
    repo_id = made_here.get(at(marks.owner.name))
    if repo_id is None:
        raise OwnerUnknown(f"its owner, repo {marks.owner.name}, wasn't made by this run")
    return replace(marks, owner=made(marks.owner, repo_id))
