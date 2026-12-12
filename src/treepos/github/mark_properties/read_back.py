"""The mark properties' definition read back from the plan format, exactly as `describe` writes
it; anything else, or another org named, is a `PlanError`."""

from treepos.framework.described import Described
from treepos.framework.plan_error import PlanError
from treepos.github.mark_properties.operations import DefineMarkProperties
from treepos.github.type_names import MARK_PROPERTIES as TYPE_NAME


def read_back(described: Described, org: str) -> DefineMarkProperties:
    if dict(described.target) != {"kind": TYPE_NAME, "org": org}:
        raise PlanError(f"defining the mark properties targets the org {org}, and only that")
    if described.op != "define":
        raise PlanError(f"{described.op} isn't an operation on the mark properties: define")
    if dict(described.preconditions) != {"absent": True} or described.changes:
        raise PlanError("defining the mark properties expects none defined, and lists nothing")
    return DefineMarkProperties()
