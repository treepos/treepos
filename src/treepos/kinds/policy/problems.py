"""What a policy's checks share: the policy's own spec, and a violation of it."""

from treepos.core.codes import Code
from treepos.core.paths import FieldPath
from treepos.framework.built import Built
from treepos.framework.problem import Problem
from treepos.kinds.policy.spec_0_1 import PolicySpec0_1

WHOLE = FieldPath()  # the object itself, not one of its fields


def spec_of(policy: Built) -> PolicySpec0_1:
    spec = policy.placed.spec
    assert isinstance(spec, PolicySpec0_1)  # a policy kind's part is given its own policies
    return spec


def named(built: Built) -> str:
    """An object as a finding names it: its kind, and its handle where it has one."""
    kind, handle = built.placed.definition.name, built.placed.handle
    return kind if handle is None else f"{kind} {handle}"


def violation(problem: str, at: FieldPath = WHOLE) -> Problem:
    return Problem(Code.POLICY_VIOLATION, {"problem": problem}, at)
