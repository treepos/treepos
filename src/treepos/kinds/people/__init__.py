"""`people`: the registry, who each handle is, as a list of accounts."""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.people.spec import PeopleSpec
from treepos.kinds.people.tree_check import tree_check

PEOPLE = Kind(
    name="people",
    role=Role.OBJECT,
    model=PeopleSpec,
    versions=(
        Version(
            line="0.1",
            spec=PeopleSpec,
            accepts={"accounts": {"account": ("0.1",)}, "retired": {"account": ("0.1",)}},
        ),
    ),
    tree_check=tree_check,
)
