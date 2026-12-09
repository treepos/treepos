"""A repo's operations as the plan format writes them.

A create names its org and the repo, and expects no repo by that name; every other operation names
the repo by GitHub's ID, with its name for whoever reads the plan, and expects the live values its
plan read. Marks are written as GitHub's custom property values, and beside those a create or a mark
sets, the name of the repo that owns it, as they hold only its ID, or none until it's made.
"""

from collections.abc import Mapping
from dataclasses import replace

from treepos.core.json import JSON
from treepos.framework.described import Described
from treepos.github.repository.marks import ORG, Marks
from treepos.github.repository.operations import (
    ArchiveRepo,
    CreateRepo,
    RepoOperation,
    RestoreRepo,
    SetMarks,
    UpdateRepo,
)
from treepos.github.repository.type_name import TYPE_NAME


def describe(operation: RepoOperation, org: str) -> Described:
    match operation:
        case CreateRepo(repo=repo):
            target: dict[str, JSON] = {"kind": TYPE_NAME, "org": org, "name": repo.name}
            topics: list[JSON] = list(repo.topics)
            made: dict[str, JSON] = {"visibility": repo.visibility, "topics": topics}
            made |= repo.provider.model_dump(exclude_none=True)
            return Described("create", target, {"absent": True}, made | _marks(repo.marks))
        case UpdateRepo(name=name, changes=changes, expect=expect):
            return Described("update", _by_id(name, expect), _json(expect), _json(changes))
        case SetMarks(name=name, marks=marks, expect=expect):
            return Described("mark", _by_id(name, expect), _json(expect), _marks(marks))
        case ArchiveRepo(name=name, marks=marks, expect=expect):
            return Described("archive", _by_id(name, expect), _json(expect), _marks(marks))
        case RestoreRepo(name=name, expect=expect):
            return Described("restore", _by_id(name, expect), _json(expect), {})


def _by_id(name: str, expect: Mapping[str, object]) -> dict[str, JSON]:
    repo_id = expect.get("id")
    if not isinstance(repo_id, int):
        raise TypeError(f"repo {name}'s operation expects no ID, which every change to one does")
    return {"kind": TYPE_NAME, "repo_id": repo_id, "name": name}


def _marks(marks: Marks | None) -> dict[str, JSON]:
    if marks is None:
        return {}
    owner: dict[str, JSON] = {} if marks.owner_name is None else {"owner": marks.owner_name}
    return owner | {"marks": _values(marks)}


def _values(marks: object) -> JSON:
    """Marks as GitHub's custom property values, or none where there are none."""
    if marks is None:
        return None
    if not isinstance(marks, Marks):
        raise TypeError(f"a repo's marks are {marks!r}, which a plan can't write")
    if marks.owner is None:  # none until it's made, where `values` has only what GitHub takes
        return {**replace(marks, owner=ORG).values(), "treepos_owner": None}
    return dict(marks.values())


def _json(values: Mapping[str, object]) -> dict[str, JSON]:
    """A repo's values but its ID, which the target names, each as JSON: topics as a list, and
    marks as their values."""
    json: dict[str, JSON] = {}
    for name, value in values.items():
        if name == "id":
            continue
        if name == "marks":
            json[name] = _values(value)
        elif isinstance(value, tuple):
            items: tuple[object, ...] = value  # pyright: ignore[reportUnknownVariableType]
            json[name] = [str(each) for each in items]
        elif isinstance(value, str | bool):
            json[name] = value
        else:
            raise TypeError(f"a repo's {name} is {value!r}, which a plan can't write")
    return json
