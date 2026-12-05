"""`organization`: a GitHub org, its people's access, and what it declares."""

from treepos.framework.kind import Kind, Role
from treepos.kinds.organization.desired import desired
from treepos.kinds.organization.spec import OrganizationSpec
from treepos.kinds.organization.tree_check import tree_check

ORGANIZATION = Kind(
    name="organization",
    role=Role.OBJECT,
    spec=OrganizationSpec,
    node=True,
    tree_check=tree_check,
    desired=desired,
)
