"""Handles written in config, read through the registry: each names an account, or is retired.

A retired handle grants nothing, so in a list it's dropped with a warning; one naming nothing at
all is an error at each use, so a person still named can't be deleted from the registry. A list
with exclusions keeps the accounts its members name that no exclusion does, compared by account,
since a handle and its aliases are one person.
"""

from collections.abc import Callable, Iterator, Sequence

from treepos.core.codes import Code
from treepos.core.paths import FieldPath
from treepos.framework.problem import Problem
from treepos.kinds.people.registry import Registry


def unresolved(
    names: Registry,
    handles: Sequence[str],
    at: Callable[[int], FieldPath],
    *,
    host: str,
    quiet: frozenset[str] = frozenset(),
) -> Iterator[Problem]:
    """A problem for each of `handles`, at `at(index)`, naming no live account; a retired one in
    `quiet` is reported elsewhere."""
    for index, handle in enumerate(handles):
        if names.retired(handle):
            if handle not in quiet:
                yield Problem(Code.RETIRED_HANDLE_USED, {"handle": handle}, at(index))
        elif names.account(handle) is None:
            problem = f"{handle} names no account on {host}"
            yield Problem(Code.PEOPLE_BINDING_INVALID, {"problem": problem}, at(index))


def accounts(names: Registry, handles: Sequence[str]) -> frozenset[int]:
    """The accounts `handles` name, the retired and unknown naming none."""
    return frozenset(a for a in map(names.account, handles) if a is not None)


def excluded(names: Registry, exclude: Sequence[str]) -> frozenset[int]:
    """The accounts `exclude` names."""
    return accounts(names, exclude)


def kept(names: Registry, members: Sequence[str], exclude: Sequence[str]) -> frozenset[int]:
    """The accounts `members` name that `exclude` doesn't."""
    return accounts(names, members) - excluded(names, exclude)


def in_order(names: Registry, handles: Sequence[str], keep: frozenset[int]) -> tuple[int, ...]:
    """The accounts of `handles` among `keep`, each once, in the order first named."""
    named = (names.account(handle) for handle in handles)
    return tuple(dict.fromkeys(a for a in named if a is not None and a in keep))


def item_at(field: str) -> Callable[[int], FieldPath]:
    """Where the item at an index of the spec's list `field`, a dotted path, is written."""
    path = tuple(field.split("."))
    return lambda index: FieldPath(("spec", *path, index))
