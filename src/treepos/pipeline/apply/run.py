"""Running `apply`: a plan read back and applied to the live-state file it was planned against, or
to live GitHub, signed in with the runner object's credential, never a raw token.

The runner is read for the org the plan applies to, as the runner says, and the plan is refused,
a `BootstrapError`, unless it may be applied to that state: by the tree it names, as the account
it names. Whenever applying changed a live-state file, even partway through, it's written back
over the file, so the next plan reads what's there; a refused plan, or one whose every operation
was skipped, leaves the file as it was. The result reports apply's own findings: the tree's were
the plan's. The runner is read from its folder alone, never from other repos: apply needs only
its top's org, its credential and its tree's ID, all of which the folder holds. Repos are read
for the tree the runner object declares.
"""

from dataclasses import dataclass
from pathlib import Path

from treepos.adapters.github_api.api.account import Account
from treepos.adapters.memory_github.live_state import dump
from treepos.adapters.memory_github.tables import writers
from treepos.catalogue import OBJECT_TYPES
from treepos.core.findings import Finding
from treepos.core.outcome import Outcome
from treepos.framework.built import Built
from treepos.framework.run import Run
from treepos.kinds.organization.login import login
from treepos.kinds.runner import held
from treepos.phases.apply.runner import Applied, apply
from treepos.pipeline import credential
from treepos.pipeline.apply.plan_file import read_plan
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.live import LiveGitHub, LiveSource, LiveStateFile
from treepos.pipeline.memory_github import from_live_state, readers, write_back
from treepos.pipeline.runner_folder import RunnerFolder, runner_folder
from treepos.pipeline.runner_tree import (
    RunnerTree,
    compile_runner,
)
from treepos.pipeline.services import REAL, Services


@dataclass(frozen=True)
class ApplyRun:
    findings: tuple[Finding, ...]
    applied: Applied
    preview: tuple[str, ...]
    sources: tuple[tuple[str, str], ...]
    plan_id: str  # the plan's, which the result names it by
    tree_id: str | None = None
    identity: Account | None = None


type Applying = tuple[Outcome[Applied], str, str | None, Account | None]  # the plan, tree, as whom


def run_apply(plan: Path, *, runner: Path, live: LiveSource, services: Services = REAL) -> ApplyRun:
    """`plan` applied to the live state; a `BootstrapError` if it can't be. `services` are how it
    opens live GitHub."""
    folder = runner_folder(runner)
    compiled = compile_runner(folder)
    top = compiled.top
    if top is None:
        why = "; ".join(finding.summary for finding in compiled.findings) or "it has no top"
        raise BootstrapError(f"the runner object can't be read, so nor can its org: {why}")
    match live:
        case LiveStateFile(path=path):
            applied, plan_id, tree, account = _to_file(plan, path, compiled, top)
        case LiveGitHub(credential=credential.RUNNER):
            applied, plan_id, tree, account = _to_github(plan, folder, compiled, top, services)
        case LiveGitHub():
            raise BootstrapError(
                "apply signs in with the runner object's credential, never a token"
            )
    return ApplyRun(applied.findings, applied.value, (), (), plan_id, tree, account)


def _to_github(
    plan: Path, folder: RunnerFolder, compiled: RunnerTree, top: Built, services: Services
) -> Applying:
    runner = compiled.tree
    assert runner is not None  # its top was read, so it was
    if held.credential(runner) is None:
        raise BootstrapError(
            "applying to GitHub signs in with the runner object's credential, which it doesn't"
            " declare; pass --live-state <file> to apply to the live-state file instead"
        )
    live = LiveGitHub(credential.RUNNER)
    state = services.open_live(live, folder=folder, secrets=services.secrets, runner=runner)
    tree, account = held.tree_id(runner), state.account
    applying = read_plan(
        plan,
        org=login(top),
        snapshot=None,
        tree_id=tree,
        identity=None if account is None else account.id,
    )
    run = Run(tree, top.node)
    applied = apply(applying.plan, OBJECT_TYPES, state.read(run), state.write(), run=run)
    return applied, applying.plan_id, tree, account


def _to_file(plan: Path, live_state: Path, compiled: RunnerTree, top: Built) -> Applying:
    assert compiled.tree is not None  # its top was read, so it was
    tree = held.tree_id(compiled.tree)
    state = from_live_state(live_state)
    github = state.github
    applying = read_plan(plan, org=login(top), snapshot=state.snapshot, tree_id=tree)
    before = dump(github)
    try:
        run = Run(tree, top.node)
        applied = apply(applying.plan, OBJECT_TYPES, readers(github, run), writers(github), run=run)
        return applied, applying.plan_id, tree, None
    finally:
        if dump(github) != before:
            write_back(github, live_state)
