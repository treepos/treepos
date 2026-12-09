"""A repo's operation read back from the plan format, exactly as `describe` writes it.

A create names its org and repo, sets its visibility, topics, any provider settings and marks if
any, and expects it absent. Every other operation names the repo by ID and name: an update changes
at least one setting and expects every setting of the repo's own as its plan saw it, and each
provider setting it changes that its plan read; a mark expects the marks it read, an archive those
and the repo unarchived, and a restore the repo archived; a mark or an archive sets marks that
parse, and a restore sets nothing. A create or a mark may name the repo that owns it, and does where
the marks' owner is none, as the plan makes that repo. Each value is checked against the `Repo`
model. Whatever else is written, or another org named, is a `PlanError`, so apply never runs an
operation it can't account for."""

from collections.abc import Mapping, Set
from dataclasses import replace
from typing import Any, cast, get_args

from pydantic import TypeAdapter, ValidationError

from treepos.core.json import JSON
from treepos.framework.described import Described
from treepos.framework.plan_error import PlanError
from treepos.github.repository.marks import ORG, PROPERTIES, Marks, UnreadableMarks, marks_of
from treepos.github.repository.model import Repo, Visibility
from treepos.github.repository.operations import (
    ArchiveRepo,
    CreateRepo,
    RepoOperation,
    RestoreRepo,
    SetMarks,
    UpdateRepo,
)
from treepos.github.repository.provider import PROVIDER, ProviderSettings
from treepos.github.repository.settings import SETTINGS
from treepos.github.repository.type_name import TYPE_NAME

_BY_ID = {"kind", "repo_id", "name"}
# What each operation on a live repo but an update expects, beside its ID.
_EXPECTS = {"mark": {"marks"}, "archive": {"archived", "marks"}, "restore": {"archived"}}


def read_back(described: Described, org: str) -> RepoOperation:
    if described.target.get("kind") != TYPE_NAME:
        raise PlanError(f"a repo's operation targets a {described.target.get('kind')}, not a repo")
    match described.op:
        case "create":
            return _create(described, org)
        case "update":
            name, expect = _by_id(described, set(SETTINGS), set(described.changes) & set(PROVIDER))
            if not described.changes:
                raise PlanError(f"an update to repo {name} changes nothing")
            changes = _settings(described.changes)
            _provider({k: v for k, v in changes.items() if k in PROVIDER})
            return UpdateRepo(name, changes=changes, expect=expect)
        case "mark" | "archive" as op:
            name, expect = _by_id(described, _EXPECTS[op])
            named = {"owner"} if op == "mark" else set[str]()
            _keys(f"a repo's {op} sets", described.changes, {"marks"}, named)
            marks = _set_marks(described.changes)
            if op == "mark":
                return SetMarks(name, marks, expect=expect)
            return ArchiveRepo(name, marks, expect=expect)
        case "restore":
            name, expect = _by_id(described, _EXPECTS["restore"])
            if described.changes:
                raise PlanError(f"restoring repo {name} changes nothing it lists")
            return RestoreRepo(name, expect=expect)
        case op:
            raise PlanError(
                f"{op} isn't an operation on a repo: create, update, mark, archive or restore"
            )


def _create(described: Described, org: str) -> CreateRepo:
    target = described.target
    _keys("a repo's create targets", target, {"kind", "org", "name"})
    if target["org"] != org:
        raise PlanError(f"a repo's create names the org {target['org']}, not {org}")
    if dict(described.preconditions) != {"absent": True}:
        raise PlanError("a repo's create expects it absent, and only that")
    changes = described.changes
    _keys("a repo's create sets", changes, {"visibility", "topics"}, {"marks", "owner", *PROVIDER})
    settings = _settings(
        {"name": target["name"], **{k: changes[k] for k in ("visibility", "topics")}}
    )
    marks = _set_marks(changes) if {"marks", "owner"} & set(changes) else None
    return CreateRepo(
        Repo(
            name=str(settings["name"]),
            visibility=_visibility(settings["visibility"]),
            topics=tuple(str(t) for t in _topics(settings["topics"])),
            marks=marks,
            provider=_provider({k: v for k, v in changes.items() if k in PROVIDER}),
        )
    )


def _by_id(
    described: Described, expected: Set[str], optional: Set[str] = frozenset()
) -> tuple[str, dict[str, object]]:
    _keys(f"a repo's {described.op} targets", described.target, _BY_ID)
    name, repo_id = described.target["name"], described.target["repo_id"]
    if not isinstance(name, str) or isinstance(repo_id, bool) or not isinstance(repo_id, int):
        raise PlanError("a change to a live repo targets it by repo_id, a number, and name")
    pre = described.preconditions
    _keys(f"a repo's {described.op} expects", pre, set(expected), optional)
    expect: dict[str, object] = {"id": repo_id}
    if "marks" in pre:
        expect["marks"] = None if pre["marks"] is None else _marks(pre["marks"])
    if "archived" in pre:
        if not isinstance(pre["archived"], bool):
            raise PlanError(f"a repo's archived is true or false, not {pre['archived']!r}")
        expect["archived"] = pre["archived"]
    return name, expect | _settings({k: v for k, v in pre.items() if k in {*SETTINGS, *PROVIDER}})


def _settings(values: Mapping[str, JSON]) -> dict[str, object]:
    """`values`, each a setting with a value a repo can hold, topics as a tuple."""
    if unknown := sorted(set(values) - {*SETTINGS, *PROVIDER}):
        raise PlanError(f"{', '.join(unknown)} isn't a setting of a repo")
    settings: dict[str, object] = {}
    for name, value in values.items():
        if name in PROVIDER:
            settings[name] = _provider_value(name, value)
        elif name == "name":
            if not isinstance(value, str) or not value:
                raise PlanError(f"a repo's name can't be {value!r}")
            settings[name] = value
        elif name == "visibility":
            settings[name] = _visibility(value)
        else:
            settings[name] = _topics(value)
    return settings


def _provider_value(name: str, value: JSON) -> object:
    """A provider setting's value, as the model types it; none is never written."""
    annotation: Any = ProviderSettings.model_fields[name].annotation  # each a field's own type
    try:
        checked = TypeAdapter[object](annotation).validate_python(value, strict=True)
    except ValidationError as error:
        raise PlanError(f"a repo's {name} can't be {value!r}") from error
    if checked is None:
        raise PlanError(f"a repo's {name} is written only with a value")
    return checked


def _provider(values: Mapping[str, object]) -> ProviderSettings:
    """Provider settings a plan writes together, as GitHub takes them."""
    try:
        return ProviderSettings.model_validate(values)
    except ValidationError as error:
        problem = error.errors()[0]["msg"]
        raise PlanError(f"a repo's provider settings can't be written: {problem}") from error


def _visibility(value: object) -> Visibility:
    for each in get_args(Visibility.__value__):
        if value == each:
            return each
    raise PlanError(f"a repo's visibility can't be {value!r}")


def _topics(value: object) -> tuple[str, ...]:
    if not isinstance(value, list | tuple):
        raise PlanError(f"a repo's topics are a list of strings, not {value!r}")
    topics: list[str] = []
    for topic in cast("list[object] | tuple[object, ...]", value):
        if not isinstance(topic, str):
            raise PlanError(f"a repo's topics are a list of strings, not {value!r}")
        topics.append(topic)
    return tuple(topics)


def _set_marks(changes: Mapping[str, JSON]) -> Marks:
    """The marks a create or a mark sets, with the name of the repo that owns it, if one does."""
    marks, name = changes.get("marks"), changes.get("owner")
    if name is not None and (not isinstance(name, str) or not name):
        raise PlanError(f"a repo's owner is a repo's name, not {name!r}")
    if not isinstance(marks, dict) or marks.get("treepos_owner", "") is not None:
        return replace(_marks(marks), owner_name=name)
    if name is None:
        raise PlanError("a repo's marks have no owner, and it names none")
    return replace(_marks({**marks, "treepos_owner": ORG}), owner=None, owner_name=name)


def _marks(value: JSON) -> Marks:
    if not isinstance(value, dict) or set(value) != set(PROPERTIES):
        raise PlanError(f"a repo's marks are its {', '.join(PROPERTIES)}, not {value!r}")
    if not all(isinstance(v, str) for v in value.values()):
        raise PlanError(f"a repo's marks are strings, not {value!r}")
    try:
        marks = marks_of({k: str(v) for k, v in value.items()})
    except UnreadableMarks as error:
        raise PlanError(f"a repo's marks can't be read: {error}") from error
    assert marks is not None  # every property is there
    return marks


def _keys(
    what: str, values: Mapping[str, JSON], expected: Set[str], optional: Set[str] = frozenset()
) -> None:
    if not expected <= set(values) <= expected | optional:
        raise PlanError(f"{what} {', '.join(sorted(expected))}, not {', '.join(sorted(values))}")
