"""Who a member list's members are: those its org keeps of what it names and excludes
(`organization/people.py`)."""

from treepos.framework.built import Built
from treepos.kinds.member_source.list.spec import ListSpec
from treepos.kinds.organization.people import list_members
from treepos.kinds.people.registry import Registry


def members_of(source: Built, org: Built, names: Registry) -> tuple[int, ...]:
    """The members of the list `source`, in `org`, whose registry is `names`."""
    spec: ListSpec = source.placed.spec
    return list_members(org, names, spec.members, spec.exclude)
