"""`people`: the registry, who each handle is, as a list of accounts."""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.people.spec_0_1 import PeopleSpec0_1
from treepos.kinds.people.tree_check import tree_check

PEOPLE = Kind(
    name="people",
    role=Role.OBJECT,
    model=PeopleSpec0_1,
    versions=(
        Version(
            line="0.1",
            spec=PeopleSpec0_1,
            accepts={"accounts": {"account": ("0.1",)}, "retired": {"account": ("0.1",)}},
        ),
    ),
    tree_check=tree_check,
)
