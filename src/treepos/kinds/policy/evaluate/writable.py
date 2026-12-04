"""What one policy makes writable on an object, as research's step 1 says.

Every entry of every rule matching the object grants: `*` every field, a path that field and what's
under it. Every `!` entry of a rule whose `match.kind` takes the object's kind takes its path out,
across the policy, whatever else the rule matches by.
"""

from collections.abc import Iterator

from treepos.framework.patterns.field_path import Concrete, FieldPathPattern, field_path
from treepos.kinds.policy.evaluate.matches import matches, matches_kind
from treepos.kinds.policy.evaluate.target import Target
from treepos.kinds.policy.rule import DENIED, Rule
from treepos.kinds.policy.spec_0_1 import PolicySpec0_1


def writable(policy: PolicySpec0_1, target: Target, path: Concrete) -> bool:
    granted = any(p.covers(path) for p in grants(policy, target))
    return granted and not any(p.covers(path) for p in denied(policy, target.kind))


def allows(policy: PolicySpec0_1, target: Target, grant: FieldPathPattern) -> bool:
    """Whether every field `grant` covers is writable under `policy`: it lies inside a grant, and
    overlaps nothing the policy takes out, which it would hand over with the rest."""
    inside = any(grant.inside(g) for g in grants(policy, target))
    overlaps = any(grant.inside(d) or d.inside(grant) for d in denied(policy, target.kind))
    return inside and not overlaps


def grants(policy: PolicySpec0_1, target: Target) -> Iterator[FieldPathPattern]:
    for rule in policy.rules:
        if matches(rule, target):
            yield from (field_path(e) for e in rule.writable if not e.startswith(DENIED))


def explicit(policy: PolicySpec0_1, target: Target) -> Iterator[tuple[Rule, FieldPathPattern]]:
    """Each path a rule matching the object names, but for `*` and `!`, with its rule."""
    for rule in policy.rules:
        if matches(rule, target):
            for entry in rule.writable:
                if entry != "*" and not entry.startswith(DENIED):
                    yield rule, field_path(entry)


def denied(policy: PolicySpec0_1, kind: str) -> Iterator[FieldPathPattern]:
    """Each path a `!` entry takes out on `kind`, across the policy."""
    for rule in policy.rules:
        if matches_kind(rule, kind):
            yield from (
                field_path(e.removeprefix(DENIED)) for e in rule.writable if e.startswith(DENIED)
            )
