"""The org's operations as the plan format writes them: there are none to write."""

from typing import assert_never

from treepos.framework.described import Described
from treepos.github.organization.operations import OrgOperation


def describe(operation: OrgOperation, org: str) -> Described:
    assert_never(operation)
