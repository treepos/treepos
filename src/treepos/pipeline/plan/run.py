"""Running `plan`: compile the tree from the runner file, then plan it against live state.

Live state is read from a live-state file, the in-memory GitHub's, whose snapshot the plan records
so apply can tell it's applied to that file; or from live GitHub, signed in with the runner's
credential or a raw token. A runner, or its credential, that couldn't be built has its findings
for the result, when it's to sign in: there's nothing to sign in with. With the runner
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
from treepos.pipeline.credential import RUNNER
from treepos.pipeline.live import LiveGitHub, LiveSource, open_live
from treepos.pipeline.preview import SOURCES, preview
from treepos.pipeline.runner_identity import spared
from treepos.pipeline.runner_repo import runner_repo
from treepos.pipeline.runner_tree import RunnerTree, compile_runner, login
from treepos.pipeline.sign_in.runner_credential import CREDENTIAL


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
    compiled = compile_runner(repo)
    sources = (repo.source,)
    if _unsigned(live, compiled):
        return PlanRun(compiled.findings, None, preview((SOURCES,)), sources)
    state = open_live(live, repo=repo, runner=compiled.tree)
    reasons = preview((SOURCES, *state.preview))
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
        root=top.node,
    )
    findings = (*found, *reconciled.findings)
    return PlanRun(findings, reconciled.value, reasons, sources, state.snapshot)


def _unsigned(live: LiveSource, compiled: RunnerTree) -> bool:
    """Whether the runner's own credential is to sign in, but it, the runner or its top org
    couldn't be built: their errors are the result, since there's nothing to sign in with."""
    if live != LiveGitHub(RUNNER):
        return False
    held = None if compiled.tree is None else compiled.tree.child(CREDENTIAL)
    unread = held is None or compiled.top is None
    return unread and any(finding.effect is not None for finding in compiled.findings)
