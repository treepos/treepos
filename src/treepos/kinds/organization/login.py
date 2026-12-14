"""An organization object's login on GitHub."""

from treepos.framework.built import Built
from treepos.kinds.organization.spec import OrganizationSpec


def login(org: Built) -> str:
    """The login of `org`, which must be an organization."""
    spec = org.placed.spec
    if not isinstance(spec, OrganizationSpec):
        raise TypeError(f"{org.placed.definition.name} isn't an organization")
    return spec.github.login
