"""Whether a rule matches an object: every field `match` gives matches, any of a list's values
matching, and nothing `exclude` gives does."""

from treepos.kinds.policy.evaluate.target import Target
from treepos.kinds.policy.match import Exclude, Match
from treepos.kinds.policy.patterns.name import name_pattern
from treepos.kinds.policy.patterns.segments import kind_pattern
from treepos.kinds.policy.rule import Rule


def matches(rule: Rule, target: Target) -> bool:
    return _selects(rule.match, target) and not (
        rule.exclude is not None and _selects(rule.exclude, target, empty=False)
    )


def _selects(selector: Match | Exclude, target: Target, *, empty: bool = True) -> bool:
    """Whether every field `selector` gives matches; one giving none matches only if `empty`."""
    fields = (selector.kind, selector.handle, selector.key, selector.depth)
    given = [f for f in fields if f is not None]
    if not given:
        return empty
    kind = selector.kind is None or any(kind_pattern(k).matches(target.kind) for k in selector.kind)
    handle = selector.handle is None or (
        target.handle is not None
        and any(name_pattern(h).matches(target.handle) for h in selector.handle)
    )
    key = selector.key is None or (
        target.key is not None and any(target.compared(k) == target.key for k in selector.key)
    )
    depth = selector.depth is None or target.depth <= selector.depth
    return kind and handle and key and depth
