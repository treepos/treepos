"""Running `apply`: a plan read back and applied to the live-state file it was planned against, or
to live GitHub, signed in with the runner's credential, as the run's settings give it, never a raw
token.

The top file is read alone, for the org the plan applies to, and the plan is refused, a
`BootstrapError`, unless it may be applied to that state: by the tree it names, as the account it
names. Whenever applying changed a live-state file, even partway through, it's written back over
the file, so the next plan reads what's there; a refused plan, or one whose every operation was
skipped, leaves the file as it was. The result reports apply's own findings: the tree's were the
plan's. Repos are read for the tree the run's settings name, by its ID.
"""

from dataclasses import dataclass
from pathlib import Path

from treepos.adapters.memory_github.tables import writers
from treepos.catalogue import OBJECT_TYPES
from treepos.core.findings import Finding
from treepos.core.outcome import Outcome
from treepos.framework.built import Built
from treepos.framework.run import Run
from treepos.kinds.organization.login import login
from treepos.phases.apply.runner import Applied, apply
from treepos.pipeline.apply.plan_file import read_plan
from treepos.pipeline.credential import RunnerCredential
from treepos.pipeline.errors import BootstrapError, Instead
from treepos.pipeline.live import LiveGitHub, LiveSource, LiveStateFile
from treepos.pipeline.memory_github import from_live_state, readers, write_back, written
from treepos.pipeline.services import REAL, Services
from treepos.pipeline.top_file import top_file
from treepos.pipeline.top_tree import top_org
from treepos.ports.sign_in import Account


@dataclass(frozen=True)
class ApplyRun:
    findings: tuple[Finding, ...]
    applied: Applied
    preview: tuple[str, ...]
    plan_id: str  # the plan's, which the result names it by
    tree_id: str | None = None
    identity: Account | None = None


type Applying = tuple[Outcome[Applied], str, Account | None]  # the plan applied, its ID, as whom


def run_apply(
    plan: Path, *, top: Path, tree_id: str, live: LiveSource, services: Services = REAL
) -> ApplyRun:
    """`plan` applied to the live state of the org `top`, the top file, holds, by the tree
    `tree_id` names; a `BootstrapError` if it can't be. `services` are how it opens live GitHub."""
    read = top_org(top_file(top))
    if read.org is None:
        why = "; ".join(finding.summary for finding in read.findings)
        raise BootstrapError(f"the top file doesn't hold an org that can be read: {why}")
    org = read.org
    match live:
        case LiveStateFile(path=path):
            applied, plan_id, account = _to_file(plan, path, org, tree_id)
        case LiveGitHub(credential=RunnerCredential()):
            applied, plan_id, account = _to_github(plan, live, org, tree_id, services)
        case LiveGitHub(credential=None):
            raise BootstrapError(
                "applying to GitHub signs in with the runner's credential, and the run is given"
                " none",
                instead=Instead.RUNNER_CREDENTIAL,
            )
        case LiveGitHub():
            raise BootstrapError(
                "apply signs in with the runner's credential, fine_grained_pat or"
                " app_installation, never a raw token"
            )
    return ApplyRun(applied.findings, applied.value, (), plan_id, tree_id, account)


def _to_github(
    plan: Path, live: LiveGitHub, org: Built, tree_id: str, services: Services
) -> Applying:
    state = services.open_live(live, secrets=services.secrets, org=login(org))
    account = state.account
    applying = read_plan(
        plan,
        org=login(org),
        snapshot=None,
        tree_id=tree_id,
        identity=None if account is None else account.id,
    )
    run = Run(tree_id, org.node)
    applied = apply(applying.plan, OBJECT_TYPES, state.read(run), state.write(), run=run)
    return applied, applying.plan_id, account


def _to_file(plan: Path, live_state: Path, org: Built, tree_id: str) -> Applying:
    state = from_live_state(live_state)
    github = state.github
    applying = read_plan(plan, org=login(org), snapshot=state.snapshot, tree_id=tree_id)
    before = written(github)
    try:
        run = Run(tree_id, org.node)
        applied = apply(applying.plan, OBJECT_TYPES, readers(github, run), writers(github), run=run)
        return applied, applying.plan_id, None
    finally:
        if written(github) != before:
            write_back(github, live_state)
