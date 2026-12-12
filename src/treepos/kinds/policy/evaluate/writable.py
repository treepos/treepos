"""What one policy makes writable on an object, as research's step 1 says.

Every entry of every rule matching the object grants: `*` every field, a path that field and what's
under it. Every `!` entry of a rule whose `match.kind` takes the object's kind takes its path out,
across the policy, whatever else the rule matches by.
"""

from collections.abc import Iterator

from treepos.kinds.policy.evaluate.matches import matches, matches_kind
from treepos.kinds.policy.evaluate.target import Target
from treepos.kinds.policy.patterns.field_path import Concrete, FieldPathPattern, field_path
from treepos.kinds.policy.rule import DENIED
from treepos.kinds.policy.spec import PolicySpec


def writable(policy: PolicySpec, target: Target, path: Concrete) -> bool:
    granted = any(p.covers(path) for p in grants(policy, target))
    return granted and not any(p.covers(path) for p in denied(policy, target.kind))


def grants(policy: PolicySpec, target: Target) -> Iterator[FieldPathPattern]:
    for rule in policy.rules:
        if matches(rule, target):
            yield from (field_path(e) for e in rule.writable if not e.startswith(DENIED))


def denied(policy: PolicySpec, kind: str) -> Iterator[FieldPathPattern]:
    """Each path a `!` entry takes out on `kind`, across the policy."""
    for rule in policy.rules:
        if matches_kind(rule, kind):
            yield from (
                field_path(e.removeprefix(DENIED)) for e in rule.writable if e.startswith(DENIED)
            )
