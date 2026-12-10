"""Running `plan`: compile the tree from the runner file, then plan it against live state.

Live state is read from a live-state file, the in-memory GitHub's, whose snapshot the plan records
so apply can tell it's applied to that file; or from live GitHub, signed in with the runner's
credential or a raw token. A runner, or its credential, that couldn't be built has its findings
for the result, when it's to sign in: there's nothing to sign in with. The runner file, and
every file a ref reads from its folder, is read from disk, the checkout the runner runs in, so
reading it makes no preview. Once the run has signed in to GitHub, the tree is compiled again,
reading every other repo a ref points into from GitHub, which makes no preview of its own: the
runner object, its credential among them, is read from the folder alone, so the second compile
reads it the same. The runner repo, which `--runner-repo-id` names, is never removed; a run that
names none, of an org with repos, warns that none is spared, and one that keeps it though no node
declares it warns that it's undeclared.
"""

from dataclasses import dataclass, field, replace
from pathlib import Path

from treepos.adapters.github_api.api import Account
from treepos.catalogue import OBJECT_TYPES
from treepos.core.findings import Finding
from treepos.core.live import Unknown
from treepos.framework.run import Run
from treepos.github.org_member.type_name import TYPE_NAME as ORG_MEMBER
from treepos.github.repository.own import with_owners
from treepos.github.repository.type_name import TYPE_NAME as REPOSITORY
from treepos.kinds.organization.alone import wanted_alone
from treepos.kinds.organization.barred import barred
from treepos.phases.desired.runner import desired
from treepos.phases.observe.runner import observe
from treepos.phases.reconcile.plan import Plan
from treepos.phases.reconcile.runner import reconcile
from treepos.pipeline.credential import RUNNER
from treepos.pipeline.live import LiveGitHub, LiveSource
from treepos.pipeline.plan.stamp import Stamp, new
from treepos.pipeline.preview import preview
from treepos.pipeline.runner_folder import runner_folder
from treepos.pipeline.runner_identity import spared
from treepos.pipeline.runner_repo_kept import runner_repo_kept
from treepos.pipeline.runner_tree import (
    RunnerTree,
    compile_runner,
    login,
    tree_id,
)
from treepos.pipeline.services import REAL, Services
from treepos.pipeline.sign_in.runner_credential import CREDENTIAL


@dataclass(frozen=True)
class PlanRun:
    findings: tuple[Finding, ...]
    plan: Plan | None  # none when the tree couldn't be read as far as its org
    preview: tuple[str, ...]  # every reason it's a preview, as the result format names them
    sources: tuple[tuple[str, str], ...] = ()  # each source override read: a repo, and its folder
    snapshot: str | None = None  # the live state's digest, which the plan was made against
    tree_id: str | None = None  # the tree's ID, which the runner object declares
    identity: Account | None = None  # the account it was read as, which it's applied as
    stamp: Stamp = field(default_factory=new)  # the plan's ID, and when it was planned


def run_plan(
    runner: Path,
    *,
    live: LiveSource,
    runner_repo_id: int | None = None,
    run_id: str | None = None,
    services: Services = REAL,
) -> PlanRun:
    """The plan for the tree `runner` roots; a `BootstrapError` if the run can't start.
    `runner_repo_id` is the runner repo's ID, which is never removed; `run_id` the workflow run
    planning, which the plan records; `services` are how it opens live state and stamps the plan."""
    stamped = replace(services.stamp(), run_id=run_id)
    folder = runner_folder(runner)
    compiled = compile_runner(folder)
    top = compiled.top
    if _unsigned(live, compiled):
        return PlanRun(compiled.findings, None, (), stamp=stamped)
    state = services.open_live(live, folder=folder, runner=compiled.tree)
    if state.source is not None and top is not None:  # signed in: other repos can be read now
        compiled = compile_runner(folder, state.source(login(top)))
        top = compiled.top
    reasons = preview(state.preview)
    if compiled.tree is None or top is None:
        return PlanRun(compiled.findings, None, reasons, snapshot=state.snapshot, stamp=stamped)
    tree = tree_id(compiled.tree)
    run = Run(tree)
    observed = observe(login(top), state.read(tree), root=top.node)
    repos = observed.value.live.get(REPOSITORY, {})
    unread = isinstance(repos, Unknown)  # nothing of them is planned, so nobody's is enough
    wanted = with_owners(
        desired(compiled.tree, run), {} if unread else repos, org=top.node, run=run
    )
    kept = runner_repo_kept(observed.value, runner_repo_id, root=top.node, wanted=wanted)
    found = (*compiled.findings, *observed.findings, *kept.findings)
    reconciled = reconcile(
        wanted,
        observed.value,
        OBJECT_TYPES,
        findings=found,
        barred=frozenset((ORG_MEMBER, str(each)) for each in barred(top)),
        wanted_alone=wanted_alone(top),
        spared=spared(None if state.account is None else state.account.id) | kept.value,
        account=None if state.account is None else state.account.id,
        run=run,
    )
    findings = (*found, *reconciled.findings)
    return PlanRun(
        findings,
        reconciled.value,
        reasons,
        snapshot=state.snapshot,
        tree_id=tree,
        identity=state.account,
        stamp=stamped,
    )


def _unsigned(live: LiveSource, compiled: RunnerTree) -> bool:
    """Whether the runner's own credential is to sign in, but it, the runner or its top org
    couldn't be built: their errors are the result, since there's nothing to sign in with."""
    if live != LiveGitHub(RUNNER):
        return False
    held = None if compiled.tree is None else compiled.tree.child(CREDENTIAL)
    unread = held is None or compiled.top is None
    return unread and any(finding.effect is not None for finding in compiled.findings)
