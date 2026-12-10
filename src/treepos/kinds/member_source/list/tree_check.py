"""A member list's rules, read through its org's people registry.

Each handle names an account or is retired, as the org's do. An excluded handle is dropped from the
members, compared by account, with a warning; an exclusion matching no member is a warning too. A
member the org suspends is dropped with a warning, but for a break-glass owner, whose suspension is
an error on the org. Every other member (`members.py`) is one of the org's members. The tree is one
org for now, so the org is the tree's; a registry that couldn't be built says nothing here, as for
the org.
"""

from collections.abc import Iterator

from treepos.core.codes import Code
from treepos.framework.built import Built
from treepos.framework.problem import Problem
from treepos.framework.tree import TreeContext
from treepos.kinds.member_source.list.members import members_of
from treepos.kinds.member_source.list.spec import ListSpec
from treepos.kinds.organization.host import HOST
from treepos.kinds.organization.people import member_accounts, org_registry
from treepos.kinds.organization.suspended import break_glass_accounts, suspended, suspended_in
from treepos.kinds.people.resolve import excluded, item_at, unresolved


def tree_check(source: Built, ctx: TreeContext) -> Iterator[Problem]:
    spec: ListSpec = source.placed.spec
    org = next(ctx.of_kind("organization"), None)
    names = None if org is None else org_registry(org)
    if org is None or names is None:  # both, so the type checker knows `org` too
        return
    members, exclusions = item_at("members"), item_at("exclude")
    yield from unresolved(names, spec.members, members, host=HOST)
    yield from unresolved(names, spec.exclude, exclusions, host=HOST)
    dropped = excluded(names, spec.exclude)
    listed = {names.account(handle) for handle in spec.members}
    for index, handle in enumerate(spec.members):
        if names.account(handle) in dropped:
            yield Problem(Code.MEMBER_EXCLUDED, {"handle": handle}, members(index))
    for index, handle in enumerate(spec.exclude):
        account = names.account(handle)
        if account is not None and account not in listed:
            yield Problem(Code.EXCLUSION_UNUSED, {"handle": handle}, exclusions(index))
    out = suspended(org)
    yield from suspended_in(
        names, spec.members, members, out, quiet=break_glass_accounts(org, names)
    )
    keeping, org_members = (
        frozenset(members_of(source, org, names)),
        frozenset(member_accounts(org, names)),
    )
    for index, handle in enumerate(spec.members):
        account = names.account(handle)
        if account in keeping and account not in org_members:
            yield Problem(Code.NOT_A_MEMBER, {"handle": handle}, members(index))
