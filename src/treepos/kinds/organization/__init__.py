"""`organization`: a GitHub org, its people's access, and what it declares."""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.organization.desired import desired
from treepos.kinds.organization.spec_0_1 import OrganizationSpec0_1
from treepos.kinds.organization.tree_check import tree_check

ORGANIZATION = Kind(
    name="organization",
    role=Role.OBJECT,
    model=OrganizationSpec0_1,
    node=True,
    versions=(
        Version(
            line="0.1",
            spec=OrganizationSpec0_1,
            accepts={
                "teams": {"team": ("0.1",)},
                "repositories": {"repository": ("0.1",)},
                "people": {"people": ("0.1",)},
            },
        ),
        Version(  # takes repository 0.2
            line="0.2",
            spec=OrganizationSpec0_1,
            accepts={
                "teams": {"team": ("0.1",)},
                "repositories": {"repository": ("0.1", "0.2")},
                "people": {"people": ("0.1",)},
            },
        ),
    ),
    tree_check=tree_check,
    desired=desired,
)
