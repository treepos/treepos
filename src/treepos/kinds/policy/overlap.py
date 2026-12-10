"""Whether two rules can meet the same kind: one of their kind patterns lies inside another."""

from treepos.kinds.policy.patterns.segments import kind_pattern
from treepos.kinds.policy.rule import Rule


def overlap(one: Rule, other: Rule) -> bool:
    return any(
        kind_pattern(a).inside(kind_pattern(b)) or kind_pattern(b).inside(kind_pattern(a))
        for a in one.match.kind
        for b in other.match.kind
    )
