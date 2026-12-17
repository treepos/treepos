"""What a policy's checks share: the policy's own spec, and a violation of it."""

from typing import Any

from treepos.core.codes import Code
from treepos.core.paths import FieldPath
from treepos.framework.built import Built
from treepos.framework.placed import Placed
from treepos.framework.problem import Problem
from treepos.kinds.policy.spec import PolicySpec

WHOLE = FieldPath()  # the object itself, not one of its fields


def spec_of(policy: Built) -> PolicySpec:
    spec = policy.placed.spec
    assert isinstance(spec, PolicySpec)  # a policy kind's part is given its own policies
    return spec


def named(placed: Placed[Any]) -> str:
    """An object as a finding names it: its kind, and its handle where it has one, or an entry's
    key."""
    kind = placed.definition.kind
    name = placed.handle if kind.key is None else kind.key(placed.spec)
    return kind.name if name is None else f"{kind.name} {name}"


def violation(problem: str, at: FieldPath = WHOLE) -> Problem:
    return Problem(Code.POLICY_VIOLATION, {"problem": problem}, at)
