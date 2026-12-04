"""The registry's rules, checked as it stands: on each host, an account ID appears once, live or
retired, and each name, a handle, an alias or a retired handle, names one account.

Each place a rule is broken is reported, after the first that holds the ID or name; an account
whose ID was taken still holds its names, so a later one taking them is reported too. An alias
that's its own account's handle names that account, so it's no clash. That handles in config name
accounts the registry has, and how a retired one is treated, are the rules of what reads it.
"""

from collections.abc import Iterator

from treepos.core.codes import Code
from treepos.core.paths import FieldPath
from treepos.framework.built import Built
from treepos.framework.problem import Problem
from treepos.framework.tree import TreeContext
from treepos.kinds.account.spec_0_1 import AccountSpec0_1


def tree_check(people: Built, ctx: TreeContext) -> Iterator[Problem]:
    ids: dict[tuple[str, int], str] = {}  # each host and ID, to the handle holding it
    names: dict[tuple[str, str], tuple[str, int]] = {}  # each host and name, to its account
    for child in people.children:  # the live accounts, then the retired, as written
        handle, spec = str(child.built.placed.handle), _spec(child.built)
        at = FieldPath(("spec",)) / child.at
        if (spec.host, spec.id) in ids:
            problem = f"account {spec.id} on {spec.host} is {ids[spec.host, spec.id]}'s already"
            yield _problem(problem, at / FieldPath(("spec", "id")))
        else:
            ids[spec.host, spec.id] = handle
        named = [(handle, at / FieldPath(("handle",)))]
        named += [(alias, at / FieldPath(("spec", "aliases"))) for alias in spec.aliases]
        for name, where in named:
            owner = names.setdefault((spec.host, name), (handle, spec.id))
            if owner != (handle, spec.id):
                problem = f"{name} on {spec.host} names {owner[0]}'s account {owner[1]} already"
                yield _problem(problem, where)


def _spec(account: Built) -> AccountSpec0_1:
    return account.placed.spec


def _problem(problem: str, at: FieldPath) -> Problem:
    return Problem(Code.PEOPLE_BINDING_INVALID, {"problem": problem}, at)
