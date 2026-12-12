"""The registry's rules, checked as it stands: an account ID appears once, live or retired, and
each name, a handle, an alias or a retired handle, names one account.

Each place a rule is broken is reported, after the first that holds the ID or name; an account
whose ID was taken still holds its names, so a later one taking them is reported too. An alias
that's its own account's handle names that account, so it's no clash. That handles in config name
accounts the registry has, and how a retired one is treated, are the rules of what reads it.
Two accounts with one handle are a repeat in the registry's lists, which every holder's check
reports (`handles_once`), so it isn't said here again.
"""

from collections.abc import Iterator

from treepos.core.codes import Code
from treepos.core.paths import FieldPath
from treepos.framework.built import Built
from treepos.framework.problem import Problem
from treepos.framework.tree import TreeContext
from treepos.kinds.account.spec import AccountSpec


def tree_check(people: Built, ctx: TreeContext) -> Iterator[Problem]:
    ids: dict[int, str] = {}  # each ID, to the handle holding it
    names: dict[str, tuple[str, int]] = {}  # each name, to its account
    for child in people.children:  # the live accounts, then the retired, as written
        handle, spec = str(child.built.placed.handle), _spec(child.built)
        at = FieldPath(("spec",)) / child.at
        if spec.id in ids:
            problem = f"account {spec.id} is {ids[spec.id]}'s already"
            yield _problem(problem, at / FieldPath(("spec", "id")))
        else:
            ids[spec.id] = handle
        named = [(handle, at / FieldPath(("handle",)))]
        named += [(alias, at / FieldPath(("spec", "aliases"))) for alias in spec.aliases]
        for name, where in named:
            owner = names.setdefault(name, (handle, spec.id))
            # two accounts with one handle are a list's repeat, which handles_once reports
            if owner != (handle, spec.id) and not (name == handle == owner[0]):
                problem = f"{name} names {owner[0]}'s account {owner[1]} already"
                yield _problem(problem, where)


def _spec(account: Built) -> AccountSpec:
    return account.placed.spec


def _problem(problem: str, at: FieldPath) -> Problem:
    return Problem(Code.PEOPLE_BINDING_INVALID, {"problem": problem}, at)
