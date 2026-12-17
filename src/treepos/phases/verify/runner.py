"""The verify phase: whether GitHub is still in the state a plan was made from.

It reads each object type an operation the plan marks verified is of, once, and checks each such
operation against that read: its precondition, as its type says. One the plan doesn't mark is
neither checked nor read for. A verified operation of a type whose live state can't be read may not
be written. It reads and decides, and writes nothing: each operation gets one refusal at most,
saying why.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from treepos.framework.object_type import ObjectType
from treepos.phases.reconcile.plan import Plan
from treepos.ports.github import Reader, ReadError


@dataclass(frozen=True)
class Refusal:
    """Why an operation may not be written."""

    reason: str
    changed: bool  # its precondition no longer holds, not that its live state couldn't be read


@dataclass(frozen=True)
class Verified:
    refusals: tuple[Refusal | None, ...]  # one for each of the plan's operations, in its order

    @classmethod
    def unchecked(cls, plan: Plan) -> Verified:
        """`plan`'s operations, none checked, so none refused."""
        return cls((None,) * len(plan.operations))


def verify(
    plan: Plan, types: Mapping[str, ObjectType[Any, Any]], readers: Mapping[str, Reader[Any]]
) -> Verified:
    """Why each of `plan`'s operations may not be written, from one read of each type it's of."""
    live: dict[str, Mapping[str, Any] | ReadError] = {}
    for name in dict.fromkeys(planned.type for planned in plan.operations if planned.verified):
        try:
            live[name] = readers[name].read(plan.org)
        except ReadError as error:
            live[name] = error
    refusals: list[Refusal | None] = []
    for planned in plan.operations:
        if not planned.verified:
            refusals.append(None)
        elif isinstance(found := live[planned.type], ReadError):
            refusals.append(Refusal(f"live state couldn't be read: {found}", changed=False))
        else:
            unmet = types[planned.type].unmet(planned.operation, found)
            refusals.append(None if unmet is None else Refusal(unmet, changed=True))
    return Verified(tuple(refusals))
