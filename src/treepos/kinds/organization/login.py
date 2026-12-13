"""An organization object's login on GitHub, from it built, or validated, as the walk tells it
before any ref in it is read."""

from typing import Any

from treepos.framework.built import Built
from treepos.framework.placed import Placed
from treepos.kinds.organization.spec import OrganizationSpec


def login(org: Built) -> str:
    """The login of `org`, which must be an organization."""
    found = placed_login(org.placed)
    if found is None:
        raise TypeError(f"{org.placed.definition.name} isn't an organization")
    return found


def placed_login(placed: Placed[Any]) -> str | None:
    """The login of `placed`, if it's an organization."""
    spec = placed.spec
    return spec.github.login if isinstance(spec, OrganizationSpec) else None
