"""Running `plan`: the tree read from the top file, then planned against live state.

Live state is read from a live-state file, the in-memory GitHub's, whose snapshot the plan records
so apply can tell it's applied to that file; or from live GitHub, signed in first with the
credential the run's settings give, the runner's or a raw token, which needs no file of the tree.
Then the tree is read once, from the top file down: the top file, and every file a ref reads from
its folder, from disk, the checkout the runner runs in, so reading it makes no preview; every other
repo a ref points into from GitHub. A top file that doesn't hold an org has its findings for the
result. The run is told the tree's ID, as its settings give it, which every mark names; the runner
repo's ID, as `--runner-repo-id` gives it; and the account live state is read as, which their
types spare (`github/repository/spare.py`, `github/org_member/spare.py`).
"""

from dataclasses import dataclass, field, replace
from pathlib import Path

from treepos.catalogue import OBJECT_TYPES
from treepos.core.findings import Finding
from treepos.framework.run import Run
from treepos.kinds.organization.login import login
from treepos.phases.desired.runner import desired
from treepos.phases.observe.runner import observe
from treepos.phases.reconcile.plan import Plan
from treepos.phases.reconcile.runner import reconcile
from treepos.pipeline.preview import preview
from treepos.pipeline.services import REAL, Services
from treepos.pipeline.sign_in.live import LiveSource
from treepos.pipeline.stamp import Stamp, new
from treepos.pipeline.tree.read import compile_top
from treepos.pipeline.tree.top_file import top_file
from treepos.ports.sign_in import Account


@dataclass(frozen=True)
class PlanRun:
    findings: tuple[Finding, ...]
    plan: Plan | None  # none when the tree couldn't be read as far as its org
    preview: tuple[str, ...]  # every reason it's a preview, as the result format names them
    snapshot: str | None = None  # the live state's digest, which the plan was made against
    tree_id: str | None = None  # the tree's ID, as the run's settings give it
    identity: Account | None = None  # the account it was read as, which it's applied as
    stamp: Stamp = field(default_factory=new)  # the plan's ID, and when it was planned


def run_plan(
    top: Path,
    *,
    tree_id: str,
    live: LiveSource,
    runner_repo_id: int | None = None,
    run_id: str | None = None,
    services: Services = REAL,
) -> PlanRun:
    """The plan for the tree `top`, the top file, holds, whose ID is `tree_id`; a
    `BootstrapError` if the run can't start. `runner_repo_id` is the runner repo's ID, which is
    never removed; `run_id` the workflow run planning, which the plan records; `services` are how
    it opens live state and stamps the plan."""
    stamped = replace(services.stamp(), run_id=run_id)
    file = top_file(top)
    state = services.open_live(live, secrets=services.secrets)
    compiled = compile_top(file, state.source)
    tree, reasons = compiled.value, preview(state.preview)
    unplanned = PlanRun(
        compiled.findings,
        None,
        reasons,
        snapshot=state.snapshot,
        tree_id=tree_id,
        identity=state.account,
        stamp=stamped,
    )
    if tree is None:
        return unplanned
    run = Run(
        tree_id, tree.node, runner_repo_id, None if state.account is None else state.account.id
    )
    observed = observe(login(tree), state.read(run), run=run)
    found = (*compiled.findings, *observed.findings)
    wanted = desired(tree, run)
    reconciled = reconcile(
        wanted.wanted,
        observed.value,
        OBJECT_TYPES,
        findings=found,
        barred=wanted.barred,
        wanted_alone=wanted.alone,
        run=run,
    )
    return replace(unplanned, findings=(*found, *reconciled.findings), plan=reconciled.value)
