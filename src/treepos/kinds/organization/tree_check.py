"""An organization's rules on the repos it declares, each with a handle of its own, and on the
people it names, read through its people registry, besides warning where its base permission
reaches the runner repo (`base_permission.py`).

Every handle it writes names an account in the registry, or is retired: in a list, a retired handle
is dropped with a warning; as break-glass, it's an error, since a break-glass owner must be
someone, and that error is all a retired break-glass owner is told. A suspended handle in a list
is dropped with a warning; as break-glass, it's an error, since a break-glass owner is never
removed, and that error is all they're told. Its owners are members without being listed as
ones, and its exclusions never drop an owner. A registry that was written but couldn't be built
holds the org already, so nothing more is said.
"""

from collections.abc import Iterator

from treepos.core.codes import Code
from treepos.core.paths import FieldPath
from treepos.framework.built import Built
from treepos.framework.problem import Problem
from treepos.framework.tree import TreeContext
from treepos.kinds.organization.base_permission import grants_runner_repo_write
from treepos.kinds.organization.people import org_registry
from treepos.kinds.organization.spec import OrganizationSpec
from treepos.kinds.organization.suspended import break_glass_accounts, suspended, suspended_in
from treepos.kinds.people.resolve import item_at, unresolved


def tree_check(org: Built, ctx: TreeContext) -> Iterator[Problem]:
    spec: OrganizationSpec = org.placed.spec
    yield from grants_runner_repo_write(spec)
    github = spec.github
    names = org_registry(org)
    if names is None:
        if spec.people is None:
            problem = "the org names people by handle, so it reads a people registry"
            yield _binding(problem, FieldPath(("spec", "people")))
        return
    break_glass = frozenset(spec.break_glass)
    yield from unresolved(names, github.owners, item_at("github.owners"), quiet=break_glass)
    yield from unresolved(names, github.members, item_at("github.members"))
    yield from unresolved(names, github.exclude_members, item_at("github.exclude_members"))
    for index, handle in enumerate(spec.break_glass):
        if names.retired(handle):
            yield _binding(
                f"{handle} is retired, so can't be break-glass", item_at("break_glass")(index)
            )
        elif names.account(handle) is None:
            yield _binding(
                f"{handle} names no account in the registry", item_at("break_glass")(index)
            )
    out = suspended(org)
    glass = break_glass_accounts(org, names)
    for index, handle in enumerate(spec.break_glass):
        if names.account(handle) in out:
            yield Problem(
                Code.BREAK_GLASS_SUSPENDED, {"handle": handle}, item_at("break_glass")(index)
            )
    yield from suspended_in(names, github.owners, item_at("github.owners"), out, quiet=glass)
    yield from suspended_in(names, github.members, item_at("github.members"), out, quiet=glass)


def _binding(problem: str, at: FieldPath) -> Problem:
    return Problem(Code.PEOPLE_BINDING_INVALID, {"problem": problem}, at)
