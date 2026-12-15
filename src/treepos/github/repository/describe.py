"""A repo's operations as the plan format writes them.

A create names its org and the repo, and expects no repo by that name; every other operation names
the repo by GitHub's ID, with its name for whoever reads the plan, and expects the live values its
plan read. Marks are written as GitHub's custom property values, and beside those a create or a mark
sets, the name of the repo that owns it, as they hold only its ID, or none until it's made
(`made.py`).
"""

from collections.abc import Mapping

from treepos.core.json import JSON
from treepos.framework.described import Described
from treepos.github.repository.made import named, written
from treepos.github.repository.marks import Marks
from treepos.github.repository.operations import (
    ArchiveRepo,
    CreateRepo,
    RepoOperation,
    RestoreRepo,
    SetProperties,
    UpdateRepo,
)
from treepos.github.repository.property_values import values_of
from treepos.github.repository.repo_id import Values
from treepos.github.type_names import REPOSITORY as TYPE_NAME


def describe(operation: RepoOperation, org: str) -> Described:
    match operation:
        case CreateRepo(repo=repo, properties=properties):
            target: dict[str, JSON] = {"kind": TYPE_NAME, "org": org, "name": repo.name}
            topics: list[JSON] = list(repo.topics)
            made: dict[str, JSON] = {"visibility": repo.visibility, "topics": topics}
            made |= repo.provider.model_dump(exclude_none=True)
            return Described("create", target, {"absent": True}, made | _marks(properties))
        case UpdateRepo(name=name, changes=changes, expect=expect):
            return Described("update", _by_id(name, expect), _json(expect), _json(changes))
        case SetProperties(name=name, properties=properties, expect=expect):
            return Described("mark", _by_id(name, expect), _json(expect), _marks(properties))
        case ArchiveRepo(name=name, properties=properties, expect=expect):
            return Described("archive", _by_id(name, expect), _json(expect), _marks(properties))
        case RestoreRepo(name=name, expect=expect):
            return Described("restore", _by_id(name, expect), _json(expect), {})


def _by_id(name: str, expect: Mapping[str, object]) -> dict[str, JSON]:
    repo_id = expect.get("id")
    if not isinstance(repo_id, int):
        raise TypeError(f"repo {name}'s operation expects no ID, which every change to one does")
    return {"kind": TYPE_NAME, "repo_id": repo_id, "name": name}


def _marks(properties: Values) -> dict[str, JSON]:
    """The marks a create or a mark sets, as the plan writes them, beside the name of the repo
    that owns them, if one does."""
    if not properties:
        return {}
    owner = named(properties)
    marks: dict[str, JSON] = {"marks": written(properties)}
    return marks if owner is None else {"owner": owner} | marks


def _values(marks: object) -> JSON:
    """Marks as GitHub's custom property values, or none where there are none."""
    if marks is None:
        return None
    if not isinstance(marks, Marks):
        raise TypeError(f"a repo's marks are {marks!r}, which a plan can't write")
    return written(values_of(marks))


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
