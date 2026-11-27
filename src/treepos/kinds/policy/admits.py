"""A policy's verdict on a ref below it, before the ref is fetched or rendered.

Each rule matching the ref applies: `deny` refuses it, and each check runs on the ref's values as
written, `when` first. `writable` doesn't apply to a ref: whether one may be written is the
writability of the field that holds it. A ref belongs to the node whose file holds it.
"""

from collections.abc import Iterator, Sequence

from treepos.core.paths import FieldPath
from treepos.framework.built import Built
from treepos.framework.pass_through import Wrapping
from treepos.framework.problem import Problem
from treepos.kinds.policy.evaluate.checks import applies, holds
from treepos.kinds.policy.evaluate.matches import matches
from treepos.kinds.policy.evaluate.target import Target
from treepos.kinds.policy.evaluate.values import dumped
from treepos.kinds.policy.problems import named, spec_of, violation


def admits(chain: Sequence[Wrapping], ref: Built) -> Iterator[Problem]:
    values, what = dumped(ref.placed.spec), named(ref)
    for wrapping in chain:
        wrapper, target = wrapping.wrapper, Target(ref, wrapping.depth)
        by = f"policy {wrapper.placed.handle}, by {wrapper.node}"
        for rule in spec_of(wrapper).rules:
            if not matches(rule, target):
                continue
            if rule.deny:
                yield violation(f"rule {rule.handle} of {by}, denies {what}")
            for check in rule.validate_:
                if applies(check, values) and not holds(check, values):
                    problem = f"{what}'s {check.path} fails rule {rule.handle} of {by}"
                    yield violation(problem, FieldPath(("spec", *check.path.split("."))))
