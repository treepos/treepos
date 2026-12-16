"""What a policy chain's defaults fill on one object, research's step 2 (concept 18).

The nearest policy first, then each policy's rules and their defaults in file order. A default
fills its path only where the object's file, or a default before it, has no key there: a value on
the way that isn't a mapping stops it, and the mappings missing on the way are created. It's its
policy's owner's write, so it fills only where every policy above its own allows the path, and a
default whose `when` doesn't hold on the object as written fills nothing. A default refused from
above, or at, through or around a field holding objects, is an error, and fills nothing. What it
fills is a copy: the file's own values are never changed.
"""

import json
from collections.abc import Iterator, Sequence
from copy import deepcopy
from dataclasses import dataclass
from typing import Any, cast

from treepos.core.paths import FieldPath
from treepos.framework.built import Built
from treepos.framework.holds import Held
from treepos.framework.pass_through import Wrapping
from treepos.framework.placed import Placed
from treepos.framework.problem import Problem
from treepos.kinds.policy.evaluate.checks import holds
from treepos.kinds.policy.evaluate.matches import matches
from treepos.kinds.policy.evaluate.target import Target
from treepos.kinds.policy.evaluate.values import MISSING, dumped, held_paths, inner
from treepos.kinds.policy.evaluate.writable import writable
from treepos.kinds.policy.patterns.field_path import field_path
from treepos.kinds.policy.problems import named, spec_of, violation
from treepos.kinds.policy.rule import Default, Rule

type Names = tuple[str, ...]  # a path into a spec, as its field names


@dataclass(frozen=True)
class Filled:
    """A default, the rule and the policy it's from, and the path it fills."""

    default: Default
    rule: Rule
    policy: Built

    @property
    def path(self) -> Names:
        return field_path(self.default.path).segments

    def named(self) -> str:
        return (
            f"the default {json.dumps(self.default.value, default=str)} from rule"
            f" {self.rule.handle} of policy {self.policy.placed.handle}, by {self.policy.node}"
        )


@dataclass(frozen=True)
class Filling:
    spec: Held  # the object's spec as its file writes it, with what the defaults filled
    filled: tuple[Filled, ...]
    blocked: tuple[Filled, ...]  # each that would fill, but for a value already there
    problems: tuple[Problem, ...]


def fill(chain: Sequence[Wrapping], placed: Placed[Any], written: Held) -> Filling:
    """What the defaults of `chain`, outermost first, fill on `placed`, written as `written`."""
    spec, values, what = written, dumped(placed.spec), named(placed)
    held = held_paths(placed.spec)
    filled: list[Filled] = []
    blocked: list[Filled] = []
    problems: list[Problem] = []
    for index, candidate in candidates(chain, placed):
        path = candidate.path
        if not all(holds(c, values) for c in candidate.default.when):
            continue
        refusing = next(
            (
                w.wrapper
                for w in reversed(chain[:index])
                if not writable(spec_of(w.wrapper), Target(placed, w.depth), path)
            ),
            None,
        )
        holding = any(related(path, h) for h in held)
        if not _absent(spec, path):
            if refusing is None and not holding:
                blocked.append(candidate)
            continue
        at = FieldPath(("spec", *path))
        if refusing is not None:
            problem = (
                f"{what}'s {candidate.default.path} isn't filled with {candidate.named()}: policy"
                f" {refusing.placed.handle} above it doesn't allow it"
            )
            problems.append(violation(problem, at))
        elif holding:
            problem = (
                f"{what}'s {candidate.default.path} isn't filled with {candidate.named()}: a"
                " default never fills a field holding objects"
            )
            problems.append(violation(problem, at))
        else:
            spec = _put(spec, path, deepcopy(candidate.default.value))
            filled.append(candidate)
    return Filling(spec, tuple(filled), tuple(blocked), tuple(problems))


def candidates(chain: Sequence[Wrapping], placed: Placed[Any]) -> Iterator[tuple[int, Filled]]:
    """Every default of every rule matching `placed`, in the order they fill, each with its
    policy's place in `chain`."""
    for index in reversed(range(len(chain))):
        wrapping = chain[index]
        target = Target(placed, wrapping.depth)
        for rule in spec_of(wrapping.wrapper).rules:
            if matches(rule, target):
                for default in rule.defaults:
                    yield index, Filled(default, rule, wrapping.wrapper)


def related(one: Sequence[str], other: Sequence[str]) -> bool:
    """Whether two paths are one, or one is under the other."""
    shortest = min(len(one), len(other))
    return tuple(one[:shortest]) == tuple(other[:shortest])


def _absent(spec: Held, path: Names) -> bool:
    holder: object = spec
    for step in path:
        if not _mapping(holder):
            return False  # a value written on the way stops the default
        holder = inner(holder, step)
        if holder is MISSING:
            return True
    return False


def _mapping(value: object) -> bool:
    return isinstance(value, dict)


def _put(spec: Held, path: Names, value: object) -> Held:
    """`spec` with `value` at `path`, a copy of each mapping on the way, creating those missing."""
    first, *rest = path
    on_the_way = spec.get(first)
    below = cast(Held, on_the_way) if _mapping(on_the_way) else {}
    return spec | {first: _put(below, tuple(rest), value) if rest else value}
