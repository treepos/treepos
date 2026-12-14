"""The plan's result: the result header, then the plan, in the plan format's subset built so far.
It names its org, by login, which apply applies it to.

Each operation is described by its object type, of `types` (the catalogue's unless given), its
target's kind the type's name, with an id, its place in the order applied, and the ids it needs. The
held nodes are listed with the codes that hold them, even where no plan could be made, and so is the
live state's snapshot it was made against. It's named by its run's ID, and says when it was planned
and in which workflow run. The format's lock digest, `generation`, `unmanaged`, `waiting` and
provenance come with what makes them.
"""

from collections.abc import Mapping
from typing import Any

from treepos.catalogue import OBJECT_TYPES
from treepos.core.codes import Code, Effect
from treepos.core.json import JSON
from treepos.core.paths import NodePath
from treepos.framework.object_type import ObjectType
from treepos.phases.reconcile.holds import held
from treepos.phases.reconcile.plan import Plan, Planned, operation_id
from treepos.pipeline.plan.run import PlanRun
from treepos.pipeline.result.header import header


def plan_result(
    run: PlanRun, types: Mapping[str, ObjectType[Any, Any]] = OBJECT_TYPES
) -> dict[str, JSON]:
    plan = run.plan
    result = header(
        "plan",
        run.findings,
        preview=run.preview,
        tree_id=run.tree_id,
        identity=run.identity,
    )
    result["plan_id"] = run.stamp.plan_id
    result["org"] = None if plan is None else plan.org
    result["planned_at"] = run.stamp.planned_at
    result["run_id"] = run.stamp.run_id
    result["snapshot"] = run.snapshot
    result["applicable"] = plan is not None and not run.preview and not stopped(run)
    result["held"] = _held(held(run.findings) if plan is None else plan.held)
    result["operations"] = [] if plan is None else _operations(plan, types)
    return result


def stopped(run: PlanRun) -> bool:
    """Whether an error stopped the run, so its plan can't be applied."""
    return any(finding.effect is Effect.RUN for finding in run.findings)


def _operations(plan: Plan, types: Mapping[str, ObjectType[Any, Any]]) -> list[JSON]:
    return [_operation(plan, index, types) for index in range(len(plan.operations))]


def _held(holds: Mapping[NodePath, tuple[Code, ...]]) -> list[JSON]:
    return [
        {"node": str(node), "codes": [code.value for code in codes]}
        for node, codes in holds.items()
    ]


def _operation(plan: Plan, index: int, types: Mapping[str, ObjectType[Any, Any]]) -> JSON:
    planned: Planned = plan.operations[index]
    described = types[planned.type].describe(planned.operation, plan.org)
    if (kind := described.target.get("kind")) != planned.type:
        # Apply reads an operation back by its target's kind, so it must be the type's name.
        raise ValueError(f"a {planned.type} operation is described as a {kind}: a bug in the type")
    return {
        "id": operation_id(index),
        "op": described.op,
        "target": dict(described.target),
        "preconditions": dict(described.preconditions),
        "changes": dict(described.changes),
        "needs": [operation_id(need) for need in planned.needs],
    }
