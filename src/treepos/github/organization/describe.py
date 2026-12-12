"""The org's change as the plan format writes it: in the org, expecting what its plan read."""

from treepos.core.json import JSON
from treepos.framework.described import Described
from treepos.github.organization.operations import OrgOperation
from treepos.github.type_names import ORGANIZATION as TYPE_NAME


def describe(operation: OrgOperation, org: str) -> Described:
    changes: dict[str, JSON] = {k: _json(k, v) for k, v in operation.changes.items()}
    expect: dict[str, JSON] = {k: _json(k, v) for k, v in operation.expect.items()}
    return Described("update", {"kind": TYPE_NAME, "org": org}, expect, changes)


def _json(name: str, value: object) -> JSON:
    if not isinstance(value, str | bool):
        raise TypeError(f"the org's {name} is {value!r}, which a plan can't write")
    return value
