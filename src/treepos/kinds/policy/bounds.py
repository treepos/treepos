"""A policy chain's verdict on one object, in research's order (concept 18).

The object is validated as written first. Then the chain's defaults fill what its file leaves
unwritten (`defaults.py`), and the object with them is validated again: an error there is the
defaults', naming each at, under or around its path, and none of them fills anything. Step 1:
across the chain, the object's writers may write a path only where every policy allows it, however
a policy below grants it. Step 2: a write that isn't writable is an error naming the nearest policy
that doesn't allow it, and any default a policy has for it, and the value that ends up is its
field's default. Step 3: every check of every rule matching the object runs on the values as they
end up, and `deny` fails every match; each failure names the rule, the policy's owner and any
default behind the value. A policy's rules apply to its child and everything in it. A ref's own
fields are never filled, nor put to step 1: whether one may be written is the writability of the
field that holds it.
"""

from collections.abc import Iterator, Sequence
from typing import Any

from treepos.core.codes import Severity
from treepos.core.findings import Finding
from treepos.core.paths import FieldPath
from treepos.framework.bounded import Bounded, Written
from treepos.framework.kind import Role
from treepos.framework.pass_through import Wrapping
from treepos.framework.placed import Placed
from treepos.framework.problem import Problem
from treepos.kinds.policy.defaults import Filled, fill, related
from treepos.kinds.policy.evaluate.checks import applies, holds
from treepos.kinds.policy.evaluate.matches import matches
from treepos.kinds.policy.evaluate.target import Target
from treepos.kinds.policy.evaluate.values import effective
from treepos.kinds.policy.evaluate.writable import writable
from treepos.kinds.policy.patterns.field_path import EACH, Concrete, field_path
from treepos.kinds.policy.problems import named, spec_of, violation


def bounds(chain: Sequence[Wrapping], written: Written) -> Bounded:
    placed, what = written.placed, named(written.placed)
    if placed.definition.kind.role is Role.REF:
        return Bounded(placed, tuple(_checked(chain, placed, placed, (), ())))
    filling = fill(chain, placed, written.spec)
    problems = list(filling.problems)
    ends, filled = placed, filling.filled
    if filled:
        outcome = written.revalidate(filling.spec)
        if outcome.value is None:
            problems += _misfits(outcome.findings, filled, what)
            filled = ()
        else:
            ends = outcome.value
            problems += _caused(outcome.findings, filled)
    problems += _checked(chain, placed, ends, filled, filling.blocked)
    return Bounded(ends, tuple(problems))


def _checked(
    chain: Sequence[Wrapping],
    placed: Placed[Any],
    ends: Placed[Any],
    filled: Sequence[Filled],
    blocked: Sequence[Filled],
) -> Iterator[Problem]:
    """Steps 1 to 3 on `placed`, as its file writes it, which ends up as `ends`."""
    policies = [(w.wrapper, spec_of(w.wrapper), Target(ends, w.depth)) for w in chain]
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
                f" allow it{_fixed(blocked, path)}"
            )
            yield violation(problem, FieldPath(("spec", *path)))
    values = effective(ends.spec, refused)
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
                    names = [s for s in field_path(check.path).segments if s != EACH]
                    behind = "".join(
                        f"; the value is {f.named()}" for f in filled if related(f.path, names)
                    )
                    problem = (
                        f"{what}'s {check.path} fails rule {rule.handle} of policy"
                        f" {wrapper.placed.handle}, by {owner}{behind}"
                    )
                    yield violation(problem, FieldPath(("spec", *check.path.split("."))))


def _fixed(blocked: Sequence[Filled], path: Concrete) -> str:
    """What a refused write's message adds: the default that would fill its path unwritten."""
    names = [str(step) for step in path]
    first = next((f for f in blocked if related(f.path, names)), None)
    return "" if first is None else f", and unwritten it's {first.named()}"


def _caused(found: Sequence[Finding], filled: Sequence[Filled]) -> Iterator[Problem]:
    """Each warning validating the object with what the defaults filled that only they cause: one
    at or under a path they filled, which the object as written had no value at."""
    for finding in found:
        names = _names(finding)
        if any(tuple(names[: len(f.path)]) == f.path for f in filled):
            yield Problem(finding.code, finding.params, finding.at or FieldPath())


def _names(finding: Finding) -> list[str]:
    """The field names of a finding's place in the object's `spec`."""
    at = finding.at or FieldPath()
    return [part for part in at.parts[1:] if isinstance(part, str)]


def _misfits(found: Sequence[Finding], filled: Sequence[Filled], what: str) -> Iterator[Problem]:
    """Each error validating the object with what the defaults filled, as the defaults'."""
    for finding in found:
        if finding.code.info.severity is not Severity.ERROR:
            continue  # a warning the object as written had already, or a value read once
        behind = [f for f in filled if related(f.path, _names(finding))] or list(filled)
        defaults = " and ".join(f.named() for f in behind)
        problem = f"{what} isn't valid with {defaults}, which fill nothing: {finding.summary}"
        yield violation(problem, finding.at or FieldPath())
