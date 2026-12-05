"""The org's change's precondition, re-checked just before it's written: each setting its plan
read is still as read."""

from collections.abc import Mapping

from treepos.github.organization.model import ADDRESS, Org
from treepos.github.organization.operations import OrgOperation
from treepos.github.organization.settings import value


def unmet(operation: OrgOperation, live: Mapping[str, Org]) -> str | None:
    org = live.get(ADDRESS)
    if org is None:
        return "the org can't be read"
    for name, expected in operation.expect.items():
        if (now := value(org, name)) != expected:
            return f"the org's {name} is {now!r} now, not {expected!r}"
    return None
