"""`people`: the registry, who each handle is, as a list of accounts."""

from treepos.framework.kind import Kind, Role
from treepos.kinds.people.spec import PeopleSpec
from treepos.kinds.people.tree_check import tree_check

PEOPLE = Kind(
    name="people",
    role=Role.OBJECT,
    spec=PeopleSpec,
    tree_check=tree_check,
)
