"""The apply phase: a plan's operations in order, each re-checked against live state, then written.

An operation is skipped when one it needs wasn't applied, when its object type's live state can't
be read, or when its precondition no longer holds, a `precondition_failed` warning; nothing is
written blind. One GitHub refuses fails, an `apply_error`, and the rest still run. Each step, its
status and its reason, is what apply's result reports for its operation; only a changed
precondition and a refusal are findings too. Only this phase is given writers.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from treepos.core.codes import Code
from treepos.core.findings import Finding
from treepos.core.outcome import Outcome
from treepos.core.paths import NodePath
from treepos.framework.object_type import ObjectType
from treepos.framework.run import Run
from treepos.phases.reconcile.plan import Plan, Planned, operation_id
from treepos.ports.github import Reader, ReadError, Writer, WriteRefused


class Status(StrEnum):
    APPLIED = "applied"
    SKIPPED = "skipped"
    FAILED = "failed"


@dataclass(frozen=True)
class Step:
    """What apply did with one operation, and why, where it wasn't applied."""

    status: Status
    reason: str | None = None


@dataclass(frozen=True)
class Applied:
    steps: tuple[Step, ...]  # one for each of the plan's operations, in its order

    @property
    def complete(self) -> bool:
        return all(step.status is Status.APPLIED for step in self.steps)


def apply(
    plan: Plan,
    types: Mapping[str, ObjectType[Any, Any]],
    readers: Mapping[str, Reader[Any]],
    writers: Mapping[str, Writer[Any]],
    *,
    run: Run,
) -> Outcome[Applied]:
    """`plan` applied to its org in `run`, whose root a removal's findings are about."""
    applying = _Applying(plan.org, types, readers, writers, run.root)
    steps: list[Step] = []
    findings: list[Finding] = []
    for index, planned in enumerate(plan.operations):
        step, finding = applying.step(index, planned, steps)
        steps.append(step)
        findings += [] if finding is None else [finding]
    return Outcome(Applied(tuple(steps)), tuple(findings))


@dataclass(frozen=True)
class _Applying:
    org: str
    types: Mapping[str, ObjectType[Any, Any]]
    readers: Mapping[str, Reader[Any]]
    writers: Mapping[str, Writer[Any]]
    root: NodePath

    def step(self, index: int, planned: Planned, done: list[Step]) -> tuple[Step, Finding | None]:
        missed = [
            operation_id(need) for need in planned.needs if done[need].status is not Status.APPLIED
        ]
        if missed:
            ids = ", ".join(f"operation {each}" for each in missed)
            return Step(Status.SKIPPED, f"{ids}, which it needs, wasn't applied"), None
        try:
            live = self.readers[planned.type].read(self.org)
        except ReadError as error:
            return Step(Status.SKIPPED, f"live state couldn't be read: {error}"), None
        node = planned.node or self.root
        params = {"operation": str(operation_id(index))}
        unmet = self.types[planned.type].unmet(planned.operation, live)
        if unmet is not None:
            finding = Finding(Code.PRECONDITION_FAILED, node, params | {"reason": unmet})
            return Step(Status.SKIPPED, unmet), finding
        try:
            self.writers[planned.type].run(self.org, planned.operation)
        except WriteRefused as error:
            finding = Finding(Code.APPLY_ERROR, node, params | {"reason": str(error)})
            return Step(Status.FAILED, str(error)), finding
        return Step(Status.APPLIED), None
