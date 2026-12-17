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
from treepos.framework.bounded import Holding
from treepos.framework.built import Built
from treepos.framework.holds import Held
from treepos.framework.pass_through import Wrapping
from treepos.framework.placed import Placed
from treepos.framework.problem import Problem
from treepos.kinds.policy.evaluate.checks import holds
from treepos.kinds.policy.evaluate.matches import matches
from treepos.kinds.policy.evaluate.target import Target, target_of
from treepos.kinds.policy.evaluate.values import MISSING, dumped, held_paths, inner
from treepos.kinds.policy.evaluate.writable import writable
from treepos.kinds.policy.patterns.field_path import EACH, Concrete, field_path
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


def fill(
    chain: Sequence[Wrapping],
    placed: Placed[Any],
    written: Held,
    holders: Sequence[Holding] = (),
) -> Filling:
    """What the defaults of `chain`, outermost first, fill on `placed`, written as `written`, held
    by `holders`."""
    spec, values, what = written, dumped(placed.spec), named(placed)
    held = held_paths(placed.spec)
    filled: list[Filled] = []
    blocked: list[Filled] = []
    problems: list[Problem] = []
    for index, candidate in candidates(chain, placed):
        if not all(holds(c, values) for c in candidate.default.when):
            continue
        for path in _places(spec, candidate.path):
            refusing = next(
                (
                    w.wrapper
                    for w in reversed(chain[:index])
                    if not writable(
                        spec_of(w.wrapper), target_of(placed, w.depth, holders, w.wrapper), path
                    )
                ),
                None,
            )
            holding = any(related(_named(path), h) for h in held)
            if not _absent(spec, path):
                if refusing is None and not holding and not any(c is candidate for c in blocked):
                    blocked.append(candidate)
                continue
            at = FieldPath(("spec", *path))
            if refusing is not None:
                problem = (
                    f"{what}'s {FieldPath(path)} isn't filled with"
                    f" {candidate.named()}: policy {refusing.placed.handle} above it doesn't allow"
                    " it"
                )
                problems.append(violation(problem, at))
            elif holding:
                problem = (
                    f"{what}'s {FieldPath(path)} isn't filled with {candidate.named()}: a default"
                    " never fills a field holding objects"
                )
                problems.append(violation(problem, at))
            else:
                spec = _put(spec, path, deepcopy(candidate.default.value))
                if not any(c is candidate for c in filled):
                    filled.append(candidate)
    return Filling(spec, tuple(filled), tuple(blocked), tuple(problems))


def _named(path: Concrete) -> Names:
    """A place's field names, each list index left out, as a kind's held paths name them."""
    return tuple(step for step in path if isinstance(step, str))


def _places(spec: Held, path: Names) -> Iterator[Concrete]:
    """Each place `path` names in `spec`: itself, or with `[]`, one in each element of the list
    there, and none where there's no list."""
    if EACH not in path:
        yield path
        return
    at = path.index(EACH)
    holder: object = spec
    for step in path[: at - 1]:
        holder = inner(holder, step)
    found = inner(holder, path[at - 1]) if at > 0 else MISSING
    if isinstance(found, list):
        for element in range(len(cast(list[object], found))):
            head: Concrete = (*path[:at], element)
            for rest in _places(_below(spec, head), path[at + 1 :]):
                yield (*head, *rest)


def _below(spec: Held, path: Concrete) -> Held:
    """What's at `path` in `spec`, as a spec to name places in, or an empty one."""
    holder: object = spec
    for step in path:
        holder = inner(holder, step)
    return cast(Held, holder) if _mapping(holder) else {}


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


def _absent(spec: Held, path: Concrete) -> bool:
    holder: object = spec
    for step in path:
        if not (_mapping(holder) or (type(step) is int and _listed(holder))):
            return False  # a value written on the way stops the default
        holder = inner(holder, step)
        if holder is MISSING:
            return True
    return False


def _mapping(value: object) -> bool:
    return isinstance(value, dict)


def _listed(value: object) -> bool:
    return isinstance(value, list)


def _put(spec: Held, path: Concrete, value: object) -> Held:
    """`spec` with `value` at `path`, a copy of each mapping and list on the way, creating the
    mappings missing."""
    return cast(Held, _put_in(spec, path, value))


def _put_in(holder: object, path: Concrete, value: object) -> object:
    first, *rest = path
    if type(first) is int and isinstance(holder, list):
        items = list(cast(list[object], holder))
        items[first] = _put_in(items[first], tuple(rest), value) if rest else value
        return items
    mapping = cast(Held, holder) if _mapping(holder) else {}
    below = mapping.get(cast(str, first))
    return mapping | {first: _put_in(below, tuple(rest), value) if rest else value}
