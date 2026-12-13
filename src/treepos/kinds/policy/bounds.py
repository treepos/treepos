"""A policy chain's verdict on one object, in research's order (concept 18).

Step 1: across the chain, the object's writers may write a path only where every policy allows
it, however a policy below grants it. Step 2: a write that isn't writable is an error naming the
nearest policy that doesn't allow it, and the value that ends up is its field's default. Step 3:
every check of every rule matching the object runs on the values as they end up, and `deny` fails
every match; each failure names the rule and the policy's owner. A policy's rules apply to its
child and everything in it. A ref's own fields are never put to step 1: whether one may be written
is the writability of the field that holds it.
"""

from collections.abc import Iterator, Sequence
from typing import Any

from treepos.core.paths import FieldPath
from treepos.framework.kind import Role
from treepos.framework.pass_through import Wrapping
from treepos.framework.placed import Placed
from treepos.framework.problem import Problem
from treepos.kinds.policy.evaluate.checks import applies, holds
from treepos.kinds.policy.evaluate.matches import matches
from treepos.kinds.policy.evaluate.target import Target
from treepos.kinds.policy.evaluate.values import effective
from treepos.kinds.policy.evaluate.writable import writable
from treepos.kinds.policy.patterns.field_path import Concrete
from treepos.kinds.policy.problems import named, spec_of, violation


def bounds(chain: Sequence[Wrapping], placed: Placed[Any]) -> Iterator[Problem]:
    policies = [(w.wrapper, spec_of(w.wrapper), Target(placed, w.depth)) for w in chain]
    refused: list[Concrete] = []
    what = named(placed)
    is_ref = placed.definition.kind.role is Role.REF
    for path in () if is_ref else Target(placed, 0).written():
        nearest = next((w for w, s, t in reversed(policies) if not writable(s, t, path)), None)
        if nearest is not None:
            refused.append(path)
            written = ".".join(map(str, path))
            problem = (
                f"{what}'s {written} isn't writable here: policy {nearest.placed.handle} doesn't"
                " allow it"
            )
            yield violation(problem, FieldPath(("spec", *path)))
    values = effective(placed.spec, refused)
    for wrapper, spec, target in policies:
        for rule in spec.rules:
            if not matches(rule, target):
                continue
            owner = str(wrapper.node)
            if rule.deny:
                policy = wrapper.placed.handle
                problem = f"rule {rule.handle} of policy {policy}, by {owner}, denies {what}"
                yield violation(problem)
            for check in rule.validate_:
                if applies(check, values) and not holds(check, values):
                    problem = (
                        f"{what}'s {check.path} fails rule {rule.handle} of policy"
                        f" {wrapper.placed.handle}, by {owner}"
                    )
                    yield violation(problem, FieldPath(("spec", *check.path.split("."))))
