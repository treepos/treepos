"""What a top file holds: an organization, until the `enterprise` and `instance` kinds are built."""

from treepos.framework.built import Built
from treepos.kinds.organization.spec import OrganizationSpec


def top_problem(top: Built) -> str | None:
    """What's wrong with `top`, the object a top file holds, if it isn't an organization."""
    if not isinstance(top.placed.spec, OrganizationSpec):
        return f"the top file holds {top.placed.definition.name}, not organization"
    return None
