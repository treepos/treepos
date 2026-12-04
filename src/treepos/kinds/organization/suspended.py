"""Who the org keeps out: `suspended` beats every list, wherever it's written (T5).

A listed handle whose account is suspended is dropped, with a warning at each list that names it,
but for a break-glass owner's: their suspension is an error at `break_glass`, all they're told.
"""

from collections.abc import Callable, Iterator, Sequence

from treepos.core.codes import Code
from treepos.core.paths import FieldPath
from treepos.framework.built import Built
from treepos.framework.problem import Problem
from treepos.kinds.organization.spec_0_1 import OrganizationSpec0_1
from treepos.kinds.people.registry import Registry
from treepos.kinds.people.resolve import accounts


def suspended(org: Built) -> frozenset[int]:
    spec = org.placed.spec
    assert isinstance(spec, OrganizationSpec0_1)
    return frozenset(spec.suspended)


def break_glass_accounts(org: Built, names: Registry) -> frozenset[int]:
    """The accounts of the org's break-glass owners."""
    spec = org.placed.spec
    assert isinstance(spec, OrganizationSpec0_1)
    return accounts(names, spec.break_glass)


def suspended_in(
    names: Registry,
    handles: Sequence[str],
    at: Callable[[int], FieldPath],
    accounts: frozenset[int],
    *,
    quiet: frozenset[int] = frozenset(),
) -> Iterator[Problem]:
    """A warning for each of `handles`, at `at(index)`, whose account is among the suspended
    `accounts`; one in `quiet` is reported elsewhere."""
    for index, handle in enumerate(handles):
        account = names.account(handle)
        if account in accounts and account not in quiet:
            yield Problem(Code.MEMBER_SUSPENDED, {"handle": handle}, at(index))
