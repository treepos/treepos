"""An organization's rules on the people it names, read through its people registry.

Every handle it writes names an account on its host, or is retired: in a list, a retired handle
is dropped with a warning; as break-glass, it's an error, since a break-glass owner must be
someone, and that error is all a retired break-glass owner is told. Its owners are among its
members, once its exclusions are dropped, compared by account, since a handle and its aliases are
one person. A registry that was written but couldn't be built, wholly or in one account, holds
the org already, so nothing more is said.
"""

from collections.abc import Iterator, Sequence

from treepos.core.codes import Code
from treepos.core.paths import FieldPath
from treepos.framework.built import Built
from treepos.framework.problem import Problem
from treepos.framework.tree import TreeContext
from treepos.kinds.organization.host import HOST
from treepos.kinds.organization.spec import OrganizationSpec
from treepos.kinds.people.registry import Registry, registry
from treepos.kinds.people.spec import PeopleSpec

PEOPLE = FieldPath(("people",))


def tree_check(org: Built, ctx: TreeContext) -> Iterator[Problem]:
    spec: OrganizationSpec = org.placed.spec
    github = spec.github
    named: list[tuple[str, Sequence[str]]] = [
        ("github.owners", github.owners),
        ("github.members", github.members),
        ("github.exclude_members", github.exclude_members),
        ("break_glass", spec.break_glass),
    ]
    people = org.child(PEOPLE)
    if people is None or not _whole(people):
        if spec.people is None and any(handles for _, handles in named):
            problem = "the org names people by handle, so it reads a people registry"
            yield _binding(problem, FieldPath(("spec", "people")))
        return
    names = registry(people, HOST)
    for field, handles in named:
        quiet = set(spec.break_glass) if field == "github.owners" else set[str]()
        yield from _resolved(names, field, handles, quiet)
    excluded = {names.account(handle) for handle in github.exclude_members}
    members = {names.account(handle) for handle in github.members} - excluded - {None}
    for index, owner in enumerate(github.owners):
        account = names.account(owner)
        if account is not None and account not in members:
            yield Problem(Code.NOT_A_MEMBER, {"handle": owner}, _at("github.owners", index))


def _resolved(
    names: Registry, field: str, handles: Sequence[str], quiet: set[str]
) -> Iterator[Problem]:
    """Each handle in `field` that names no live account; `quiet` ones are reported elsewhere."""
    for index, handle in enumerate(handles):
        at = _at(field, index)
        if names.retired(handle):
            if field == "break_glass":
                yield _binding(f"{handle} is retired, so can't be break-glass", at)
            elif handle not in quiet:
                yield Problem(Code.RETIRED_HANDLE_USED, {"handle": handle}, at)
        elif names.account(handle) is None:
            yield _binding(f"{handle} names no account on {HOST}", at)


def _whole(people: Built) -> bool:
    """Whether every account the registry writes was built; one that wasn't is its own error."""
    spec: PeopleSpec = people.placed.spec
    return len(people.children) == len(spec.accounts) + len(spec.retired)


def _at(field: str, index: int) -> FieldPath:
    return FieldPath(("spec", *field.split("."), index))


def _binding(problem: str, at: FieldPath) -> Problem:
    return Problem(Code.PEOPLE_BINDING_INVALID, {"problem": problem}, at)
