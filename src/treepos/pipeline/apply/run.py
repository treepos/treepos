"""Running `apply`: a plan read back and applied to the live-state file it was planned against, or
to live GitHub, signed in with the runner's credential, as the run's settings give it, never a raw
token.

It signs in with what the run's settings give, and applies the plan to the org it names, reading
nothing of the tree. The plan is refused, a `BootstrapError`, unless it may be applied to that
state: by the tree it names, as the account it names. Whenever applying changed a live-state
file, even partway through, it's written back over the file, so the next plan reads what's there;
a refused plan, or one whose every operation was skipped, leaves the file as it was. The result
reports apply's own findings, about the root, since a plan names no node: the tree's were the
plan's. Repos are read for the tree the run's settings name, by its ID.
"""

from dataclasses import dataclass
from pathlib import Path

from treepos.adapters.memory_github.tables import writers
from treepos.catalogue import OBJECT_TYPES
from treepos.core.findings import Finding
from treepos.core.json import JSON
from treepos.core.outcome import Outcome
from treepos.core.paths import NodePath
from treepos.framework.run import Run
from treepos.phases.apply.runner import Applied, apply
from treepos.pipeline.apply.plan_file import PlanFile, read_plan
from treepos.pipeline.memory_github import from_live_state, readers, write_back, written
from treepos.pipeline.services import REAL, Services
from treepos.pipeline.sign_in.credential import RunnerCredential
from treepos.pipeline.sign_in.live import Live, LiveGitHub, LiveStateFile
from treepos.ports.sign_in import Account


@dataclass(frozen=True)
class ApplyRun:
    findings: tuple[Finding, ...]
    applied: Applied
    preview: tuple[str, ...]
    plan_id: str  # the plan's, which the result names it by
    operations: tuple[JSON, ...]  # the plan's, as its file holds them
    tree_id: str | None = None
    identity: Account | None = None


type Applying = tuple[Outcome[Applied], PlanFile, Account | None]  # what was applied, as whom


def run_apply(
    plan: Path, *, tree_id: str, to: LiveStateFile | RunnerCredential, services: Services = REAL
) -> ApplyRun:
    """`plan` applied to the live state of the org it names, by the tree `tree_id` names: `to` a
    live-state file, or live GitHub signed in with the runner's credential; a `BootstrapError` if
    it can't be. `services` are how it opens live GitHub."""
    match to:
        case LiveStateFile(path=path):
            applied, applying, account = _to_file(plan, path, tree_id)
        case RunnerCredential():
            state = services.open_live(LiveGitHub(to), secrets=services.secrets)
            applied, applying, account = _to_github(plan, state, tree_id)
    return ApplyRun(
        applied.findings,
        applied.value,
        (),
        applying.plan_id,
        applying.operations,
        tree_id,
        account,
    )


def _to_github(plan: Path, state: Live, tree_id: str) -> Applying:
    account = state.account
    applying = read_plan(
        plan, snapshot=None, tree_id=tree_id, identity=None if account is None else account.id
    )
    run = Run(tree_id, NodePath())
    applied = apply(applying.plan, OBJECT_TYPES, state.read(run), state.write(), run=run)
    return applied, applying, account


def _to_file(plan: Path, live_state: Path, tree_id: str) -> Applying:
    state = from_live_state(live_state)
    github = state.github
    applying = read_plan(plan, snapshot=state.snapshot, tree_id=tree_id)
    before = written(github)
    try:
        run = Run(tree_id, NodePath())
        applied = apply(applying.plan, OBJECT_TYPES, readers(github, run), writers(github), run=run)
        return applied, applying, None
    finally:
        if written(github) != before:
            write_back(github, live_state)
