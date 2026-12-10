"""Who a member list's members are: the accounts it names, in the order first named, but for those
it excludes or its org suspends."""

from treepos.framework.built import Built
from treepos.kinds.member_source.list.spec import ListSpec
from treepos.kinds.organization.suspended import suspended
from treepos.kinds.people.registry import Registry
from treepos.kinds.people.resolve import in_order, kept


def members_of(source: Built, org: Built, names: Registry) -> tuple[int, ...]:
    """The members of the list `source`, in `org`, whose registry is `names`."""
    spec: ListSpec = source.placed.spec
    keep = kept(names, spec.members, spec.exclude) - suspended(org)
    return in_order(names, spec.members, keep)
