"""An org operation read back from the plan format: there are none, so a plan file that names
one is a `PlanError`."""

from treepos.framework.described import Described
from treepos.framework.plan_error import PlanError
from treepos.github.organization.operations import OrgOperation


def read_back(described: Described, org: str) -> OrgOperation:
    raise PlanError(f"{described.op} isn't an operation on the org: it has none")
