"""Whether a rule matches an object: every field `match` gives matches, any of a list's values
matching, and nothing `exclude` gives does. A handle never matches an entry, which has a key."""

from treepos.framework.patterns.name import name_pattern
from treepos.framework.patterns.segments import kind_pattern, version_pattern
from treepos.kinds.policy.evaluate.target import Target
from treepos.kinds.policy.match import Exclude, Match
from treepos.kinds.policy.rule import Rule


def matches(rule: Rule, target: Target) -> bool:
    return _selects(rule.match, target) and not (
        rule.exclude is not None and _selects(rule.exclude, target, empty=False)
    )


def matches_kind(rule: Rule, kind: str) -> bool:
    """Whether the rule's `match.kind` takes `kind`, whatever else it matches by."""
    return any(kind_pattern(each).matches(kind) for each in rule.match.kind)


def _selects(selector: Match | Exclude, target: Target, *, empty: bool = True) -> bool:
    """Whether every field `selector` gives matches; one giving none matches only if `empty`."""
    given = [
        f
        for f in (selector.kind, selector.handle, selector.key, selector.version, selector.depth)
        if f is not None
    ]
    if not given:
        return empty
    kind = selector.kind is None or any(kind_pattern(k).matches(target.kind) for k in selector.kind)
    handle = selector.handle is None or (
        target.handle is not None
        and any(name_pattern(h).matches(target.handle) for h in selector.handle)
    )
    key = selector.key is None  # no entry kind is built yet, so a key matches nothing
    version = selector.version is None or any(
        version_pattern(v).matches(target.version) for v in selector.version
    )
    depth = selector.depth is None or target.depth <= selector.depth
    return kind and handle and key and version and depth
