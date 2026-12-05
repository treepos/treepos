"""An org operation's precondition, re-checked just before it's written: there are none."""

from collections.abc import Mapping
from typing import assert_never

from treepos.github.organization.model import Org
from treepos.github.organization.operations import OrgOperation


def unmet(operation: OrgOperation, live: Mapping[str, Org]) -> str | None:
    assert_never(operation)
