"""A policy's checks across what it passes through, research's step 4, each at the policy on its
own subtree: the policies inside it, its child, and everything nested in the child.

A `distinct` counts the values written at its path across every match, at most `max` of them,
compared by type as `const` compares, so `1` and `true` are two. A `required` rule needs a match.
Neither is checked where an object of the subtree is in a held node, since what a held node holds
is unknown; a write refused as not writable already holds its node. A check is never compared
with an ancestor's: every check of every policy above an object runs on it (`bounds.py`).
"""

from collections.abc import Iterator

from treepos.core.paths import NodePath
from treepos.framework.built import Built
from treepos.framework.problem import Problem
from treepos.kinds.policy.evaluate.matches import matches
from treepos.kinds.policy.evaluate.target import Target
from treepos.kinds.policy.evaluate.values import at, dumped
from treepos.kinds.policy.patterns.field_path import field_path
from treepos.kinds.policy.problems import spec_of, violation


def subtree_bounds(
    policy: Built, child: Built, held: frozenset[NodePath]
) -> Iterator[tuple[Built, Problem]]:
    spec, inside = spec_of(policy), list(_subtree(policy, child))
    known = not any(built.file_node in held for built, _ in inside)
    targets = [Target(built.placed, depth) for built, depth in inside]
    who = f"policy {policy.placed.handle}, by {policy.node}"
    for rule in spec.rules if known else ():
        matched = [t for t in targets if matches(rule, t)]
        if rule.distinct is not None:
            path = field_path(rule.distinct.path)
            values = {(type(v), repr(v)) for t in matched for v in at(dumped(t.spec), path) or ()}
            if len(values) > rule.distinct.max:
                problem = (
                    f"{_count(len(values))} at {rule.distinct.path} below {who}, whose rule"
                    f" {rule.handle} allows at most {rule.distinct.max}"
                )
                yield child, violation(problem)
        if rule.required and not matched:
            yield child, violation(f"nothing below {who}, is what its rule {rule.handle} requires")


def _subtree(policy: Built, child: Built) -> Iterator[tuple[Built, int]]:
    """What `policy` passes through, each with its depth below the child."""
    after = child.wrapped_by[child.wrapped_by.index(policy) + 1 :]
    base = len(child.node.handles)
    yield from ((w, 0) for w in after)
    yield from _all(child, base, wrapped=False)


def _all(built: Built, base: int, *, wrapped: bool) -> Iterator[tuple[Built, int]]:
    depth = len(built.node.handles) - base
    if wrapped:
        yield from ((w, depth) for w in built.wrapped_by)
    yield built, depth
    for child in built.children:
        yield from _all(child.built, base, wrapped=True)


def _count(values: int) -> str:
    return "1 value" if values == 1 else f"{values} values"
