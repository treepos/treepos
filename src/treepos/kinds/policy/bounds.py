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
from treepos.framework.bounded import Bounded, Holding, Written
from treepos.framework.built import Built
from treepos.framework.kind import Role
from treepos.framework.pass_through import Wrapping
from treepos.framework.placed import Placed
from treepos.framework.problem import Problem
from treepos.kinds.policy.defaults import Filled, fill, related
from treepos.kinds.policy.evaluate.checks import applies, holds
from treepos.kinds.policy.evaluate.matches import matches
from treepos.kinds.policy.evaluate.target import Target, target_of
from treepos.kinds.policy.evaluate.values import effective, held_paths
from treepos.kinds.policy.evaluate.writable import writable
from treepos.kinds.policy.patterns.field_path import EACH, Concrete, FieldPathPattern, field_path
from treepos.kinds.policy.patterns.field_path import names as field_names
from treepos.kinds.policy.problems import named, spec_of, violation
from treepos.kinds.policy.rule import DENIED


def bounds(chain: Sequence[Wrapping], written: Written) -> Bounded:
    placed, what = written.placed, named(written.placed)
    if placed.definition.kind.role is Role.REF:
        return Bounded(placed, tuple(_checked(chain, placed, placed, (), ())))
    holders = written.holders
    filling = fill(chain, placed, written.spec, holders)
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
    problems += _checked(chain, placed, ends, filled, filling.blocked, holders)
    return Bounded(ends, tuple(problems))


def _checked(
    chain: Sequence[Wrapping],
    placed: Placed[Any],
    ends: Placed[Any],
    filled: Sequence[Filled],
    blocked: Sequence[Filled],
    holders: Sequence[Holding] = (),
) -> Iterator[Problem]:
    """Steps 1 to 3 on `placed`, as its file writes it, which ends up as `ends`, held by
    `holders`."""
    policies = [
        (w.wrapper, spec_of(w.wrapper), target_of(ends, w.depth, holders, w.wrapper)) for w in chain
    ]
    refused: list[Concrete] = []
    what = named(placed)
    is_ref = placed.definition.kind.role is Role.REF
    written = () if is_ref else Target(placed, 0).written()
    nearest: dict[Concrete, Built] = {}
    for path in written:
        refusing = next((w for w, s, t in reversed(policies) if not writable(s, t, path)), None)
        if refusing is not None:
            nearest[path] = refusing
            refused.append(path)
    reported = _reported(refused, written)
    for path, first in reported.items():
        problem = (
            f"{what}'s {FieldPath(path)} isn't writable here: policy"
            f" {nearest[first].placed.handle} doesn't allow it{_fixed(blocked, path)}"
        )
        yield violation(problem, FieldPath(("spec", *path)))
    values = effective(ends.spec, reported)
    held = held_paths(ends.spec)
    for wrapper, spec, target in policies:
        for rule in spec.rules:
            if not matches(rule, target):
                continue
            owner = str(wrapper.node)
            for entry in rule.writable:
                reached = _through(field_path(entry.removeprefix(DENIED)), held)
                if reached is not None:
                    problem = (
                        f"rule {rule.handle} of policy {wrapper.placed.handle}, by {owner},"
                        f" writes {entry}, which reaches into {'.'.join(reached)}, a field holding"
                        " objects: a rule on their own kind says what's writable on them"
                    )
                    yield violation(problem)
            if rule.deny:
                policy = wrapper.placed.handle
                problem = f"rule {rule.handle} of policy {policy}, by {owner}, denies {what}"
                yield violation(problem)
            for check in rule.validate_:
                if applies(check, values) and not holds(check, values):
                    names = field_path(check.path).segments
                    behind = "".join(
                        f"; the value is {f.named()}" for f in filled if related(f.path, names)
                    )
                    problem = (
                        f"{what}'s {check.path} fails rule {rule.handle} of policy"
                        f" {wrapper.placed.handle}, by {owner}{behind}"
                    )
                    yield violation(problem, FieldPath(("spec", *check.path.split("."))))


def _reported(refused: Sequence[Concrete], written: Sequence[Concrete]) -> dict[Concrete, Concrete]:
    """The refused writes to report, each with the first refused write it stands for: the
    outermost list, at any depth, nothing written in which is writable, once, and otherwise each
    write."""
    refusing = set(refused)
    holding_writable = {  # each list something writable is written in
        w[:index]
        for w in written
        if w not in refusing
        for index, step in enumerate(w)
        if type(step) is int
    }
    reported: dict[Concrete, Concrete] = {}
    for path in refused:
        lists = (path[:index] for index, step in enumerate(path) if type(step) is int)
        reported.setdefault(next((p for p in lists if p not in holding_writable), path), path)
    return reported


def _through(pattern: FieldPathPattern, held: Sequence[Sequence[str]]) -> tuple[str, ...] | None:
    """The field holding objects that a `writable` path steps into, if it does: an element of it,
    or anything under it, but not the field itself."""
    for path in held:
        rest = _past(pattern.segments, tuple(path))
        if rest is not None and (rest or pattern.open):
            return tuple(path)
    return None


def _past(segments: Sequence[str], field: Sequence[str]) -> tuple[str, ...] | None:
    """What `segments` names past `field`, any `[]` on the way to it skipped; none if it doesn't
    name `field`."""
    steps = 0
    for index, segment in enumerate(segments):
        if steps == len(field):
            return tuple(segments[index:])
        if segment == EACH:
            continue
        if segment != field[steps]:
            return None
        steps += 1
    return () if steps == len(field) else None


def _fixed(blocked: Sequence[Filled], path: Concrete) -> str:
    """What a refused write's message adds: the default that would fill its path unwritten."""
    first = next((f for f in blocked if related(f.path, field_names(path))), None)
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
    return list(field_names(at.parts[1:]))


def _misfits(found: Sequence[Finding], filled: Sequence[Filled], what: str) -> Iterator[Problem]:
    """Each error validating the object with what the defaults filled, as the defaults'."""
    for finding in found:
        if finding.code.info.severity is not Severity.ERROR:
            continue  # a warning the object as written had already, or a value read once
        behind = [f for f in filled if related(f.path, _names(finding))] or list(filled)
        defaults = " and ".join(f.named() for f in behind)
        problem = f"{what} isn't valid with {defaults}, which fill nothing: {finding.summary}"
        yield violation(problem, finding.at or FieldPath())
