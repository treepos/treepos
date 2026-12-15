"""An owner the plan makes: a repo whose file declares repos, made in the same run as they are, so
it has no ID when the plan is made, which their marks name it by.

Such marks name a pending owner (`owner.py`), and their values a repo by its name (`repo_id.py`).
Here is what follows from that: the plan writes their owner as null, beside the owner's name, and
reads that back; and each operation that writes them waits for the owner's create.
"""

from collections.abc import Callable
from dataclasses import replace

from treepos.core.json import JSON
from treepos.framework.object_type import Key
from treepos.framework.plan_error import PlanError
from treepos.github.repository.address import at
from treepos.github.repository.marks import Marks
from treepos.github.repository.owner import ORG, OrgOwner, PendingOwner, RepoOwner, value_of
from treepos.github.repository.repo_id import RepoId, Values
from treepos.github.type_names import REPOSITORY as TYPE_NAME
from treepos.github.values.marks import OWNER


def waits_for(values: Values) -> tuple[Key, ...]:
    """The create of each repo `values` name that the plan makes."""
    return tuple(
        (TYPE_NAME, at(each.name))
        for each in values.values()
        if isinstance(each, RepoId) and each.id is None
    )


def written(values: Values) -> dict[str, JSON]:
    """`values` as the plan writes them: each repo named by its ID, null if it's to be made."""
    return {name: _written(each) for name, each in values.items()}


def _written(value: str | RepoId) -> JSON:
    if isinstance(value, str):
        return value
    return None if value.id is None else str(value.id)


def named(values: Values) -> str | None:
    """The name of the repo `values` name, if one: the plan tells it beside, as the values hold
    only its ID."""
    return next((each.name for each in values.values() if isinstance(each, RepoId)), None)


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
