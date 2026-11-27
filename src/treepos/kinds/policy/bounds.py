"""A policy chain's verdict on one object, in research's order (concept 18).

Step 1: across the chain, the object's writers may write a path only where every policy allows
it; a policy's explicit grant an ancestor doesn't allow is that policy's error, naming the
ancestor. Step 2: a write that isn't writable is an error naming the nearest policy that doesn't
allow it, and the value that ends up is the version's default. Step 3: every check of every rule
matching the object runs on the values as they end up, and `deny` fails every match; each failure
names the rule and the policy's owner. A policy's rules apply to its child and everything in it.
"""

from collections.abc import Iterator, Sequence

from treepos.core.codes import Code
from treepos.core.paths import FieldPath
from treepos.framework.built import Built
from treepos.framework.pass_through import Wrapping
from treepos.framework.patterns.field_path import Concrete
from treepos.framework.problem import Problem
from treepos.kinds.policy.evaluate.checks import applies, holds
from treepos.kinds.policy.evaluate.matches import matches
from treepos.kinds.policy.evaluate.target import Target
from treepos.kinds.policy.evaluate.values import effective
from treepos.kinds.policy.evaluate.writable import allows, explicit, writable
from treepos.kinds.policy.spec import PolicySpec


def bounds(chain: Sequence[Wrapping], built: Built) -> Iterator[tuple[Built, Problem]]:
    policies = [(w.wrapper, _spec(w.wrapper), Target(built, w.depth)) for w in chain]
    for index, (wrapper, spec, target) in enumerate(policies):
        for rule, path in explicit(spec, target):
            for above, above_spec, above_target in policies[:index]:
                if not allows(above_spec, above_target, path):
                    problem = (
                        f"rule {rule.handle} makes {path.text} writable on {target.kind}, which"
                        f" policy {above.placed.handle} doesn't allow"
                    )
                    yield wrapper, _violation(problem, FieldPath(("spec", "rules")))
    refused: list[Concrete] = []
    named = _named(built)
    for path in Target(built, 0).written():
        nearest = next((w for w, s, t in reversed(policies) if not writable(s, t, path)), None)
        if nearest is not None:
            refused.append(path)
            written = ".".join(map(str, path))
            problem = (
                f"{named}'s {written} isn't writable here: policy {nearest.placed.handle} doesn't"
                " allow it"
            )
            yield built, _violation(problem, FieldPath(("spec", *path)))
    values = effective(built.placed.spec, refused)
    for wrapper, spec, target in policies:
        for rule in spec.rules:
            if not matches(rule, target):
                continue
            owner = str(wrapper.node)
            if rule.deny:
                policy = wrapper.placed.handle
                problem = f"rule {rule.handle} of policy {policy}, by {owner}, denies {named}"
                yield built, _violation(problem)
            for check in rule.validate_:
                if applies(check, values) and not holds(check, values):
                    problem = (
                        f"{named}'s {check.path} fails rule {rule.handle} of policy"
                        f" {wrapper.placed.handle}, by {owner}"
                    )
                    yield built, _violation(problem, FieldPath(("spec", *check.path.split("."))))


def _named(built: Built) -> str:
    """An object as a finding names it: its kind, and its handle where it has one."""
    kind, handle = built.placed.definition.name, built.placed.handle
    return kind if handle is None else f"{kind} {handle}"


def _spec(wrapper: Built) -> PolicySpec:
    spec = wrapper.placed.spec
    assert isinstance(spec, PolicySpec)  # the part is the policy kind's, given its own
    return spec


WHOLE = FieldPath()  # the object itself, not one of its fields


def _violation(problem: str, at: FieldPath = WHOLE) -> Problem:
    return Problem(Code.POLICY_VIOLATION, {"problem": problem}, at)
