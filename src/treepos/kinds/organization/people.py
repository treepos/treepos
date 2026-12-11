"""An organization's people: its registry, as built, and its members' accounts.

Every member list, the org's own and a team's, keeps the same accounts of what it names and
excludes (`list_members`), as `suspended` beats every list (`suspended.py`).

A registry that was written but couldn't be built, wholly or in one account, is no registry to
read: its own errors hold the org, and nothing read through it would be right.
"""

from collections.abc import Sequence

from treepos.core.paths import FieldPath
from treepos.framework.built import Built
from treepos.framework.tree import TreeContext
from treepos.kinds.organization.host import HOST
from treepos.kinds.organization.spec import OrganizationSpec
from treepos.kinds.organization.suspended import suspended
from treepos.kinds.people.registry import Registry, registry
from treepos.kinds.people.resolve import in_order, kept
from treepos.kinds.people.spec import PeopleSpec

PEOPLE = FieldPath(("people",))


def org_registry(org: Built) -> Registry | None:
    """The org's registry on its host, if it was built whole."""
    people = org.child(PEOPLE)
    if people is None:
        return None
    spec: PeopleSpec = people.placed.spec
    if len(people.children) != len(spec.accounts) + len(spec.retired):
        return None
    return registry(people, HOST)


def tree_org(ctx: TreeContext) -> tuple[Built, Registry] | None:
    """The org every object of the tree is in, as a tree is one org for now, and its registry; none
    if either wasn't built whole."""
    org = next(ctx.of_kind("organization"), None)
    names = None if org is None else org_registry(org)
    return None if org is None or names is None else (org, names)


def member_accounts(org: Built, names: Registry) -> tuple[int, ...]:
    """The accounts of the org's members, as `list_members` keeps them."""
    spec = org.placed.spec
    assert isinstance(spec, OrganizationSpec)
    return list_members(org, names, spec.github.members, spec.github.exclude_members)


def list_members(
    org: Built, names: Registry, members: Sequence[str], exclude: Sequence[str]
) -> tuple[int, ...]:
    """The accounts a list's `members` name, each once, in the order first named, but for those
    retired, those its `exclude` names and those `org` suspends."""
    return in_order(names, members, kept(names, members, exclude) - suspended(org))
