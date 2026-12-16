"""Whether a check holds on an object's values: its `when` first, then every keyword on the value
at its path, on each element where the path has `[]`. A path with no value fails every keyword.
`some` holds where one element of the list meets every one of its conditions.

Values compare by type as well as value, so `true` is never `1`.
"""

from collections.abc import Sequence
from typing import cast

from treepos.kinds.policy.check import Check, Condition, Element
from treepos.kinds.policy.evaluate.values import at
from treepos.kinds.policy.patterns.field_path import field_path
from treepos.kinds.policy.patterns.name import name_pattern


def applies(check: Check, values: object) -> bool:
    return all(holds(condition, values) for condition in check.when)


def holds(condition: Element, values: object) -> bool:
    found = at(values, field_path(condition.path))
    if found is None:
        return False
    each_element = "[]" in condition.path
    if not each_element and len(found) != 1:
        return False
    return all(_keywords(condition, value) for value in found)


def _keywords(c: Element, value: object) -> bool:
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
    some = c.some if isinstance(c, Condition) else None
    if c.includes is not None or some is not None:
        if not isinstance(value, list):
            return False
        items = cast(Sequence[object], value)
        if c.includes is not None and not all(
            any(_same(item, want) for item in items) for want in c.includes
        ):
            return False
        if some is not None and not any(all(holds(each, item) for each in some) for item in items):
            return False
    return True


def _same(value: object, want: object) -> bool:
    return type(value) is type(want) and value == want


def _number(value: object) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)
