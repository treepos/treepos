"""A policy's checks across what it passes through, research's step 4, each at the policy on its
own subtree: the policies inside it, its child, and everything nested in the child.

A `distinct` counts the values written at its path across every match, at most `max` of them,
compared by type as `const` compares, so `1` and `true` are two. A `required` rule needs a match.
Neither is checked where an object of the subtree is in a held node, since what a held node holds
is unknown; a write refused as not writable already holds its node. Each `glob` lies inside the
glob of every ancestor's check at the same path, on a kind both rules match. And a check looser
than an ancestor's at the same path, with the same `when`, on such a kind, adds nothing:
`redundant_rules`.
"""

from collections.abc import Iterator, Sequence

from treepos.core.codes import Code
from treepos.core.paths import FieldPath, NodePath
from treepos.framework.built import Built
from treepos.framework.pass_through import Wrapping
from treepos.framework.patterns.field_path import field_path
from treepos.framework.patterns.name import name_pattern
from treepos.framework.problem import Problem
from treepos.kinds.policy.check import KEYWORDS, Check
from treepos.kinds.policy.evaluate.matches import matches
from treepos.kinds.policy.evaluate.target import Target
from treepos.kinds.policy.evaluate.values import at, dumped
from treepos.kinds.policy.overlap import overlap
from treepos.kinds.policy.problems import spec_of, violation
from treepos.kinds.policy.rule import Rule
from treepos.kinds.policy.spec_0_1 import PolicySpec0_1


def subtree_bounds(
    policy: Built, child: Built, above: Sequence[Wrapping], held: frozenset[NodePath]
) -> Iterator[tuple[Built, Problem]]:
    spec, inside = spec_of(policy), list(_subtree(policy, child))
    known = not any(t.built.file_node in held for t in inside)
    who = f"policy {policy.placed.handle}, by {policy.node}"
    for rule in spec.rules if known else ():
        matched = [t for t in inside if matches(rule, t)]
        if rule.distinct is not None:
            path = field_path(rule.distinct.path)
            values = {
                (type(v), repr(v))
                for t in matched
                for v in at(dumped(t.built.placed.spec), path) or ()
            }
            if len(values) > rule.distinct.max:
                problem = (
                    f"{_count(len(values))} at {rule.distinct.path} below {who}, whose rule"
                    f" {rule.handle} allows at most {rule.distinct.max}"
                )
                yield child, violation(problem)
        if rule.required and not matched:
            yield child, violation(f"nothing below {who}, is what its rule {rule.handle} requires")
    yield from _against_ancestors(policy, spec, above)


def _against_ancestors(
    policy: Built, spec: PolicySpec0_1, above: Sequence[Wrapping]
) -> Iterator[tuple[Built, Problem]]:
    for index, rule in enumerate(spec.rules):
        for checked, check in enumerate(rule.validate_):
            where = FieldPath(("spec", "rules", index, "validate", checked))
            for ancestor in above:
                theirs_by = f"policy {ancestor.wrapper.placed.handle}, by {ancestor.wrapper.node}"
                for other, theirs in _same_path(spec_of(ancestor.wrapper), rule, check):
                    for pattern in _outside(check, theirs):
                        problem = (
                            f"rule {rule.handle}'s glob {pattern} at {check.path} reaches outside"
                            f" rule {other.handle} of {theirs_by}"
                        )
                        yield policy, violation(problem, where)
                    if check.when == theirs.when and _looser(check, theirs):
                        problem = (
                            f"rule {rule.handle}'s check on {check.path} is looser than rule"
                            f" {other.handle} of {theirs_by}, so adds nothing"
                        )
                        yield policy, Problem(Code.REDUNDANT_RULES, {"problem": problem}, where)


def _same_path(spec: PolicySpec0_1, rule: Rule, check: Check) -> Iterator[tuple[Rule, Check]]:
    for other in spec.rules:
        if overlap(rule, other):
            yield from ((other, theirs) for theirs in other.validate_ if theirs.path == check.path)


def _outside(mine: Check, theirs: Check) -> Iterator[str]:
    """Each of `mine`'s glob patterns that lies inside none of `theirs`."""
    if mine.glob is None or theirs.glob is None:
        return
    for pattern in mine.glob:
        if not any(name_pattern(pattern).inside(name_pattern(g)) for g in theirs.glob):
            yield pattern


def _looser(mine: Check, theirs: Check) -> bool:
    """Whether `mine` allows all that `theirs` does: on the same keywords, none tighter and one
    looser. A keyword only `mine` has could be tighter, so it's never looser then."""
    if _keywords(mine) - _keywords(theirs):
        return False
    verdicts = [_compare(keyword, mine, theirs) for keyword in _keywords(mine) & _keywords(theirs)]
    return bool(verdicts) and all(v >= 0 for v in verdicts) and any(v > 0 for v in verdicts)


def _keywords(check: Check) -> set[str]:
    present = {k for k in KEYWORDS if getattr(check, k) is not None}
    return {"in_" if k == "const" else k for k in present}  # const is an in of one


def _compare(keyword: str, mine: Check, theirs: Check) -> int:
    """1 where `mine` is looser on `keyword`, 0 where it's the same, -1 where tighter."""
    if keyword == "in_":
        a, b = set(_allowed(mine)), set(_allowed(theirs))
        return 1 if b < a else 0 if a == b else -1
    if keyword == "includes":
        a, b = set(mine.includes or ()), set(theirs.includes or ())
        return 1 if a < b else 0 if a == b else -1
    if keyword == "glob":
        return 0  # a glob's own rule, that it lies inside the ancestor's, is checked apart
    mine_value, theirs_value = getattr(mine, keyword), getattr(theirs, keyword)
    looser = mine_value < theirs_value if keyword == "min" else mine_value > theirs_value
    return 1 if looser else 0 if mine_value == theirs_value else -1


def _allowed(check: Check) -> tuple[object, ...]:
    return (check.const,) if check.const is not None else tuple(check.in_ or ())


def _subtree(policy: Built, child: Built) -> Iterator[Target]:
    """What `policy` passes through, each with its depth below the child."""
    after = child.wrapped_by[child.wrapped_by.index(policy) + 1 :]
    base = len(child.node.handles)
    yield from (Target(w, 0) for w in after)
    yield from _all(child, base, wrapped=False)


def _all(built: Built, base: int, *, wrapped: bool) -> Iterator[Target]:
    depth = len(built.node.handles) - base
    if wrapped:
        yield from (Target(w, depth) for w in built.wrapped_by)
    yield Target(built, depth)
    for child in built.children:
        yield from _all(child.built, base, wrapped=True)


def _count(values: int) -> str:
    return "1 value" if values == 1 else f"{values} values"
