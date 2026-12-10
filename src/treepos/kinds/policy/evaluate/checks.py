"""Whether a check holds on an object's values: its `when` first, then every keyword on the value
at its path, on each element where the path has `[]`. A path with no value fails every keyword.

Values compare by type as well as value, so `true` is never `1`.
"""

from collections.abc import Sequence
from typing import cast

from treepos.kinds.policy.check import Check, Condition
from treepos.kinds.policy.evaluate.values import at
from treepos.kinds.policy.patterns.field_path import field_path
from treepos.kinds.policy.patterns.name import name_pattern


def applies(check: Check, values: object) -> bool:
    return all(holds(condition, values) for condition in check.when)


def holds(condition: Condition, values: object) -> bool:
    found = at(values, field_path(condition.path))
    if found is None:
        return False
    each_element = "[]" in condition.path
    if not each_element and len(found) != 1:
        return False
    return all(_keywords(condition, value) for value in found)


def _keywords(c: Condition, value: object) -> bool:
    if c.const is not None and not _same(value, c.const):
        return False
    if c.in_ is not None and not any(_same(value, each) for each in c.in_):
        return False
    if c.glob is not None and not any(name_pattern(g).matches(value) for g in c.glob):
        return False
    if c.min is not None and not (_number(value) and cast(float, value) >= c.min):
        return False
    if c.max is not None and not (_number(value) and cast(float, value) <= c.max):
        return False
    if c.includes is not None:
        if not isinstance(value, list):
            return False
        held = cast(Sequence[object], value)
        return all(any(_same(item, want) for item in held) for want in c.includes)
    return True


def _same(value: object, want: object) -> bool:
    return type(value) is type(want) and value == want


def _number(value: object) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)
