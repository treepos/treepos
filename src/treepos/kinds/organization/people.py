"""An organization's people: its registry, as built, and its members' accounts.

A registry that was written but couldn't be built, wholly or in one account, is no registry to
read: its own errors hold the org, and nothing read through it would be right.
"""

from treepos.core.paths import FieldPath
from treepos.framework.built import Built
from treepos.kinds.organization.host import HOST
from treepos.kinds.organization.spec_0_1 import OrganizationSpec0_1
from treepos.kinds.organization.suspended import suspended
from treepos.kinds.people.registry import Registry, registry
from treepos.kinds.people.resolve import kept
from treepos.kinds.people.spec_0_1 import PeopleSpec0_1

PEOPLE = FieldPath(("people",))


def org_registry(org: Built) -> Registry | None:
    """The org's registry on its host, if it was built whole."""
    people = org.child(PEOPLE)
    if people is None:
        return None
    spec: PeopleSpec0_1 = people.placed.spec
    if len(people.children) != len(spec.accounts) + len(spec.retired):
        return None
    return registry(people, HOST)


def member_accounts(org: Built, names: Registry) -> frozenset[int]:
    """The accounts of the org's members, once its exclusions and the suspended are dropped."""
    spec = org.placed.spec
    assert isinstance(spec, OrganizationSpec0_1)
    return kept(names, spec.github.members, spec.github.exclude_members) - suspended(org)
