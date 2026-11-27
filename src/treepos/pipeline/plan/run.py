"""Running `plan`: compile the tree from the runner file, then plan it against live state.

Live state is read from a live-state file, the in-memory GitHub's, until the GitHub adapter is
built, and the plan records the file's snapshot, so apply can tell it's applied to that file. With
the runner repo read from its folder, every result is a preview, applied only to that file.
"""

from dataclasses import dataclass
from pathlib import Path

from treepos.catalogue import OBJECT_TYPES
from treepos.core.findings import Finding
from treepos.phases.desired.runner import desired
from treepos.phases.observe.runner import observe
from treepos.phases.reconcile.plan import Plan
from treepos.phases.reconcile.runner import reconcile
from treepos.pipeline.memory_github import from_live_state, readers
from treepos.pipeline.runner_repo import PREVIEW, runner_repo
from treepos.pipeline.runner_tree import compile_runner, login


@dataclass(frozen=True)
class PlanRun:
    findings: tuple[Finding, ...]
    plan: Plan | None  # none when the tree couldn't be read as far as its org
    preview: tuple[str, ...]  # every reason it's a preview, as the result format names them
    sources: tuple[tuple[str, str], ...] = ()  # each repo read from a local folder, and the folder
    snapshot: str | None = None  # the live state's digest, which the plan was made against


def run_plan(runner: Path, *, live_state: Path) -> PlanRun:
    """The plan for the tree `runner` roots; a `BootstrapError` if the run can't start."""
    repo = runner_repo(runner)
    state = from_live_state(live_state)
    sources = ((repo.file.repo, str(repo.folder)),)
    compiled = compile_runner(repo)
    top = compiled.top
    if compiled.tree is None or top is None:
        return PlanRun(compiled.findings, None, PREVIEW, sources, state.snapshot)
    observed = observe(login(top), readers(state.github), root=top.node)
    found = (*compiled.findings, *observed.findings)
    reconciled = reconcile(desired(compiled.tree), observed.value, OBJECT_TYPES, findings=found)
    findings = (*found, *reconciled.findings)
    return PlanRun(findings, reconciled.value, PREVIEW, sources, state.snapshot)
