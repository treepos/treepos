"""The org's change read back from the plan format, exactly as `describe` writes it: in this org,
changing at least one setting the org has, each to a value it can hold, its base permission only to
one treepos sets, and expecting only values of settings it changes. Whatever else is written, or
another org named, is a `PlanError`."""

from collections.abc import Mapping
from typing import Any, get_args

from pydantic import TypeAdapter, ValidationError

from treepos.core.json import JSON
from treepos.framework.described import Described
from treepos.framework.plan_error import PlanError
from treepos.github.organization.model import WRITTEN, Permission
from treepos.github.organization.operations import OrgOperation, UpdateOrg
from treepos.github.organization.provider import PROVIDER, OrgProviderSettings
from treepos.github.organization.settings import SETTINGS
from treepos.github.type_names import ORGANIZATION as TYPE_NAME


def read_back(described: Described, org: str) -> OrgOperation:
    if dict(described.target) != {"kind": TYPE_NAME, "org": org}:
        raise PlanError(f"a change to the org targets the org {org}, and only that")
    if described.op != "update":
        raise PlanError(f"{described.op} isn't an operation on the org: update")
    if not described.changes:
        raise PlanError("an update to the org changes nothing")
    changes = _settings(described.changes)
    if changes.get("default_repository_permission") not in (None, *WRITTEN):
        raise PlanError("the org's base permission is set only to none or read")
    if extra := sorted(set(described.preconditions) - set(changes)):
        raise PlanError(f"an update to the org expects {', '.join(extra)}, which it doesn't change")
    return UpdateOrg(changes, _settings(described.preconditions))


def _settings(values: Mapping[str, JSON]) -> dict[str, object]:
    if unknown := sorted(set(values) - set(SETTINGS)):
        raise PlanError(f"{', '.join(unknown)} isn't a setting of the org")
    return {name: _value(name, value) for name, value in values.items()}


def _value(name: str, value: JSON) -> object:
    if name == "default_repository_permission":
        if value not in get_args(Permission.__value__):
            raise PlanError(f"the org's {name} can't be {value!r}")
        return value
    annotation: Any = (
        OrgProviderSettings.model_fields[name].annotation if name in PROVIDER else bool | None
    )
    try:
        checked = TypeAdapter[object](annotation).validate_python(value, strict=True)
    except ValidationError as error:
        raise PlanError(f"the org's {name} can't be {value!r}") from error
    if checked is None:
        raise PlanError(f"the org's {name} is written only with a value")
    return checked
