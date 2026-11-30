"""Apply's result: the result header, whether every operation applied, and each one's status.

It names the plan it applied by its ID. Each operation is listed by its ID in the plan, as
applied, skipped or failed, with the reason.
"""

from treepos.core.json import JSON
from treepos.phases.reconcile.plan import operation_id
from treepos.pipeline.apply.run import ApplyRun
from treepos.pipeline.result.header import header


def apply_result(run: ApplyRun, *, engine_ref: str | None = None) -> dict[str, JSON]:
    result = header(
        "apply",
        run.findings,
        sources=run.sources,
        preview=run.preview,
        tree_id=run.tree_id,
        identity=run.identity,
        engine_ref=engine_ref,
    )
    result["plan_id"] = run.plan_id
    result["complete"] = run.applied.complete
    result["operations"] = [
        {"id": operation_id(position), "status": step.status.value, "reason": step.reason}
        for position, step in enumerate(run.applied.steps)
    ]
    return result
