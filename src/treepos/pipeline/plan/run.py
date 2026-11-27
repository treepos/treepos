"""Running `plan`: compile the tree from the runner file, then plan it against live state.

Live state is read from a live-state file, the in-memory GitHub's, whose snapshot the plan records
so apply can tell it's applied to that file; or from live GitHub, with a raw token. With the runner
repo read from its folder, every result is a preview, applied only to a live-state file.
"""

from dataclasses import dataclass
from pathlib import Path

from treepos.catalogue import OBJECT_TYPES
from treepos.core.findings import Finding
from treepos.phases.desired.runner import desired
from treepos.phases.observe.runner import observe
from treepos.phases.reconcile.plan import Plan
from treepos.phases.reconcile.runner import reconcile
from treepos.pipeline.live import LiveSource, open_live
from treepos.pipeline.preview import SOURCES, preview
from treepos.pipeline.runner_identity import spared
from treepos.pipeline.runner_repo import runner_repo
from treepos.pipeline.runner_tree import compile_runner, login


@dataclass(frozen=True)
class PlanRun:
    findings: tuple[Finding, ...]
    plan: Plan | None  # none when the tree couldn't be read as far as its org
    preview: tuple[str, ...]  # every reason it's a preview, as the result format names them
    sources: tuple[tuple[str, str], ...] = ()  # each repo read from a local folder, and the folder
    snapshot: str | None = None  # the live state's digest, which the plan was made against


def run_plan(runner: Path, *, live: LiveSource) -> PlanRun:
    """The plan for the tree `runner` roots; a `BootstrapError` if the run can't start."""
    repo = runner_repo(runner)
    state = open_live(live, repo=repo)
    sources = (repo.source,)
    reasons = preview((SOURCES, *state.preview))
    compiled = compile_runner(repo)
    top = compiled.top
    if compiled.tree is None or top is None:
        return PlanRun(compiled.findings, None, reasons, sources, state.snapshot)
    observed = observe(login(top), state.readers, root=top.node)
    found = (*compiled.findings, *observed.findings)
    reconciled = reconcile(
        desired(compiled.tree),
        observed.value,
        OBJECT_TYPES,
        findings=found,
        spared=spared(state.identity),
    )
    findings = (*found, *reconciled.findings)
    return PlanRun(findings, reconciled.value, reasons, sources, state.snapshot)
