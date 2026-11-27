"""A policy's rules on itself, which the validator's static pass checks.

A rule matches by handle or by key, never both: an object has a handle, an entry a key. A `!`
entry never covers a path another entry of the policy names explicitly, on a kind both match.
And a policy's handle is unique among the policies of the node it stands in.
"""

from collections.abc import Iterator, Sequence

from treepos.core.codes import Code
from treepos.core.paths import FieldPath
from treepos.framework.built import Built
from treepos.framework.patterns.field_path import field_path
from treepos.framework.patterns.segments import kind_pattern
from treepos.framework.problem import Problem
from treepos.framework.tree import TreeContext
from treepos.kinds.policy.rule import DENIED, Rule
from treepos.kinds.policy.spec import PolicySpec


def tree_check(policy: Built, ctx: TreeContext) -> Iterator[Problem]:
    spec: PolicySpec = policy.placed.spec
    for index, rule in enumerate(spec.rules):
        if rule.match.handle is not None and rule.match.key is not None:
            problem = (
                f"rule {rule.handle} matches by handle and by key: an object has a handle,"
                " an entry a key"
            )
            yield _invalid(problem, FieldPath(("spec", "rules", index, "match")))
    yield from _covered(spec.rules)
    for other in ctx.of_kind("policy"):
        if (
            other is not policy
            and other.node == policy.node
            and other.placed.handle == policy.placed.handle
        ):
            problem = (
                f"policy {policy.placed.handle} is written twice in {policy.node}: a policy's"
                " handle is unique in its node"
            )
            yield Problem(Code.DUPLICATE_ENTRY, {"problem": problem}, FieldPath(("handle",)))
            break


def _covered(rules: Sequence[Rule]) -> Iterator[Problem]:
    for index, rule in enumerate(rules):
        for at, entry in enumerate(rule.writable):
            if not entry.startswith(DENIED):
                continue
            taken = field_path(entry.removeprefix(DENIED))
            for other in rules:
                if not _overlap(rule, other):
                    continue
                for named in other.writable:
                    if named == "*" or named.startswith(DENIED):
                        continue
                    if field_path(named).inside(taken):
                        problem = (
                            f"{entry} covers {named}, which rule {other.handle} names:"
                            " write one or the other"
                        )
                        yield _invalid(problem, FieldPath(("spec", "rules", index, "writable", at)))


def _overlap(one: Rule, other: Rule) -> bool:
    """Whether two rules' kinds share a kind: one pattern lies inside another."""
    return any(
        kind_pattern(a).inside(kind_pattern(b)) or kind_pattern(b).inside(kind_pattern(a))
        for a in one.match.kind
        for b in other.match.kind
    )


def _invalid(problem: str, at: FieldPath) -> Problem:
    return Problem(Code.POLICY_INVALID, {"problem": problem}, at)
