"""Running `plan`: compile the tree from the runner file, then plan it against live state.

Live state is read from a live-state file, the in-memory GitHub's, whose snapshot the plan records
so apply can tell it's applied to that file; or from live GitHub, signed in with the runner's
credential or a raw token. A runner, or its credential, that couldn't be built has its findings
for the result, when it's to sign in: there's nothing to sign in with. The runner file is read
from its folder, as the runner reads its checkout; a result is a preview, applied only to a
live-state file, when anything below it was read through a ref from the folder, standing in for
a repo on GitHub. A run
that reads repos, any against live GitHub, and one whose tree or live-state file has any, needs
its runner repo named, whose ID marks them, or it stops; the runner repo is never removed.
"""

from dataclasses import dataclass
from pathlib import Path

from treepos.adapters.github_api.api import Account
from treepos.catalogue import OBJECT_TYPES
from treepos.core.findings import Finding
from treepos.framework.identity import Identity
from treepos.framework.tree import TreeContext
from treepos.github.repository.placing import placing
from treepos.github.repository.type_name import TYPE_NAME as REPOSITORY
from treepos.phases.desired.runner import desired
from treepos.phases.observe.runner import observe
from treepos.phases.reconcile.plan import Plan
from treepos.phases.reconcile.runner import reconcile
from treepos.pipeline.credential import RUNNER
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.live import LiveGitHub, LiveSource, open_live
from treepos.pipeline.preview import SOURCES, preview
from treepos.pipeline.runner_identity import spared
from treepos.pipeline.runner_repo import RunnerRepo, runner_repo
from treepos.pipeline.runner_repo_kept import runner_repo_kept
from treepos.pipeline.runner_repo_ref import RunnerRepoRef
from treepos.pipeline.runner_tree import RunnerTree, compile_runner, login, read_from_folders
from treepos.pipeline.sign_in.runner_credential import CREDENTIAL


@dataclass(frozen=True)
class PlanRun:
    findings: tuple[Finding, ...]
    plan: Plan | None  # none when the tree couldn't be read as far as its org
    preview: tuple[str, ...]  # every reason it's a preview, as the result format names them
    sources: tuple[tuple[str, str], ...] = ()  # each repo read from a local folder, and the folder
    snapshot: str | None = None  # the live state's digest, which the plan was made against
    tree_id: str | None = None  # the runner repo's ID and the runner file's path, where known
    identity: Account | None = None  # the account it was read as, which it's applied as


def run_plan(
    runner: Path, *, live: LiveSource, runner_repo_ref: RunnerRepoRef | None = None
) -> PlanRun:
    """The plan for the tree `runner` roots; a `BootstrapError` if the run can't start.
    `runner_repo_ref` names the runner repo to live GitHub."""
    repo = runner_repo(runner)
    compiled = compile_runner(repo)
    top = compiled.top
    local = top is None or read_from_folders(top, repo.file)
    sources = (repo.source,) if local else ()
    if _unsigned(live, compiled):
        return PlanRun(compiled.findings, None, preview((SOURCES,) if local else ()), sources)
    state = open_live(live, repo=repo, runner=compiled.tree, runner_repo=runner_repo_ref)
    reasons = preview(((SOURCES,) if local else ()) + state.preview)
    if compiled.tree is None or top is None:
        return PlanRun(compiled.findings, None, reasons, sources, state.snapshot)
    identity = None if state.runner_repo is None else Identity.of(state.runner_repo, top.node)
    declares = next(TreeContext(compiled.tree).of_kind(REPOSITORY), None) is not None
    if identity is None and (declares or state.has_repos(login(top))):
        raise BootstrapError(
            "the run reads the org's repos, so it needs its runner repo: pass --runner-repo-id"
            " or --runner-repo, or name runner_repo in the live-state file"
        )
    placed = None if identity is None else placing(identity)
    observed = observe(login(top), state.read(placed), root=top.node)
    found = (*compiled.findings, *observed.findings)
    reconciled = reconcile(
        desired(compiled.tree, identity),
        observed.value,
        OBJECT_TYPES,
        findings=found,
        spared=spared(None if state.account is None else state.account.id)
        | runner_repo_kept(observed.value, identity),
    )
    findings = (*found, *reconciled.findings)
    tree = None if identity is None else tree_id(identity, repo)
    return PlanRun(
        findings, reconciled.value, reasons, sources, state.snapshot, tree, state.account
    )


def tree_id(identity: Identity, repo: RunnerRepo) -> str:
    """The tree's ID: its runner repo's, and the runner file's path in it."""
    return f"{identity.tree}:{repo.file.path}"


def _unsigned(live: LiveSource, compiled: RunnerTree) -> bool:
    """Whether the runner's own credential is to sign in, but it, the runner or its top org
    couldn't be built: their errors are the result, since there's nothing to sign in with."""
    if live != LiveGitHub(RUNNER):
        return False
    held = None if compiled.tree is None else compiled.tree.child(CREDENTIAL)
    unread = held is None or compiled.top is None
    return unread and any(finding.effect is not None for finding in compiled.findings)
