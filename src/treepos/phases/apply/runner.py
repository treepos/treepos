"""The apply phase: a plan's operations written in order, as `verify` found them, with no read
between.

An operation is skipped when one it needs wasn't applied, or when `verify` refused it: its object
type's live state couldn't be read, or its precondition no longer holds, a `precondition_failed`
warning. One GitHub refuses fails, an `apply_error`, and the rest still run. Each operation gets a
step, its status and its reason; only a changed precondition and a refusal are findings too.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from treepos.core.codes import Code
from treepos.core.findings import Finding
from treepos.core.outcome import Outcome
from treepos.core.paths import NodePath
from treepos.framework.run import Run
from treepos.phases.reconcile.plan import Plan, Planned, operation_id
from treepos.phases.verify.runner import Verified
from treepos.ports.github import Writer, WriteRefused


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
    plan: Plan, verified: Verified, writers: Mapping[str, Writer[Any]], *, run: Run
) -> Outcome[Applied]:
    """`plan` applied to its org in `run`, whose root its findings are about, as `verified` says
    each operation may be written."""
    applying = _Applying(plan.org, verified, writers, run.root)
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
    verified: Verified
    writers: Mapping[str, Writer[Any]]
    root: NodePath

    def step(self, index: int, planned: Planned, done: list[Step]) -> tuple[Step, Finding | None]:
        missed = [
            operation_id(need) for need in planned.needs if done[need].status is not Status.APPLIED
        ]
        if missed:
            ids = ", ".join(f"operation {each}" for each in missed)
            return Step(Status.SKIPPED, f"{ids}, which it needs, wasn't applied"), None
        params = {"operation": str(operation_id(index))}
        if (refused := self.verified.refusals[index]) is not None:
            reason = refused.reason
            changed = Finding(Code.PRECONDITION_FAILED, self.root, params | {"reason": reason})
            return Step(Status.SKIPPED, reason), changed if refused.changed else None
        try:
            self.writers[planned.type].run(self.org, planned.operation)
        except WriteRefused as error:
            finding = Finding(Code.APPLY_ERROR, self.root, params | {"reason": str(error)})
            return Step(Status.FAILED, str(error)), finding
        return Step(Status.APPLIED), None
