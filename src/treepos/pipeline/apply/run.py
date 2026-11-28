"""Running `apply`: a plan read back and applied to the live-state file it was planned against, or
to live GitHub, signed in with the runner object's credential, never a raw token.

The runner is read for the org the plan applies to, as the runner says, and the plan is refused,
a `BootstrapError`, unless it may be applied to that state: by the tree it names, as the account
it names. Whenever applying changed a live-state file, even partway through, it's written back
over the file, so the next plan reads what's there; a refused plan, or one whose every operation
was skipped, leaves the file as it was. A tree read through refs from local folders is a preview,
never applied to GitHub. The result reports apply's own findings: the tree's were the plan's.
Repos are read for the tree whose runner repo the file names, or `--runner-repo-id` or
`--runner-repo` names to GitHub.
"""

from dataclasses import dataclass
from pathlib import Path

from treepos.adapters.github_api.api import Account
from treepos.adapters.memory_github.live_state import dump
from treepos.catalogue import OBJECT_TYPES
from treepos.core.findings import Finding
from treepos.core.outcome import Outcome
from treepos.framework.built import Built
from treepos.framework.identity import Identity
from treepos.github.repository.placing import placing
from treepos.phases.apply.runner import Applied, apply
from treepos.pipeline import credential
from treepos.pipeline.apply.plan_file import read_plan
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.live import NAMED_IN_FILE, LiveGitHub, LiveSource, LiveStateFile, open_live
from treepos.pipeline.memory_github import (
    from_live_state,
    readers,
    runner_repo_id,
    write_back,
    writers,
)
from treepos.pipeline.plan.run import tree_id
from treepos.pipeline.preview import SOURCES
from treepos.pipeline.runner_repo import RunnerRepo, runner_repo
from treepos.pipeline.runner_repo_ref import RunnerRepoRef
from treepos.pipeline.runner_tree import RunnerTree, compile_runner, login, read_from_folders
from treepos.pipeline.sign_in.runner_credential import CREDENTIAL


@dataclass(frozen=True)
class ApplyRun:
    findings: tuple[Finding, ...]
    applied: Applied
    preview: tuple[str, ...]
    sources: tuple[tuple[str, str], ...]
    tree_id: str | None = None
    identity: Account | None = None


type Applying = tuple[Outcome[Applied], str | None, Account | None]  # and the tree, and as whom


def run_apply(
    plan: Path, *, runner: Path, live: LiveSource, runner_repo_ref: RunnerRepoRef | None = None
) -> ApplyRun:
    """`plan` applied to the live state; a `BootstrapError` if it can't be."""
    repo = runner_repo(runner)
    compiled = compile_runner(repo)
    top = compiled.top
    if top is None:
        why = "; ".join(finding.summary for finding in compiled.findings) or "it has no top"
        raise BootstrapError(f"the runner object can't be read, so nor can its org: {why}")
    local = read_from_folders(top, repo.file)
    sources = (repo.source,) if local else ()
    reasons = (SOURCES,) if local else ()
    match live:
        case LiveStateFile(path=path):
            if runner_repo_ref is not None:
                raise BootstrapError(NAMED_IN_FILE)
            applied, tree, account = _to_file(plan, path, top, repo)
        case LiveGitHub(credential=credential.RUNNER):
            if local:
                raise BootstrapError(
                    "the tree is read through refs from local folders, so it's a preview, which"
                    " is never applied to GitHub"
                )
            applied, tree, account = _to_github(plan, repo, compiled, top, runner_repo_ref)
        case LiveGitHub():
            raise BootstrapError(
                "apply signs in with the runner object's credential, never a token"
            )
    return ApplyRun(applied.findings, applied.value, reasons, sources, tree, account)


def _to_github(
    plan: Path, repo: RunnerRepo, compiled: RunnerTree, top: Built, ref: RunnerRepoRef | None
) -> Applying:
    runner = compiled.tree
    assert runner is not None  # its top was read, so it was
    if runner.child(CREDENTIAL) is None:
        raise BootstrapError(
            "applying to GitHub signs in with the runner object's credential, which it doesn't"
            " declare; pass --live-state <file> to apply to the live-state file instead"
        )
    if ref is None:
        raise BootstrapError(
            "applying to GitHub reads the org's repos, so it needs the runner repo: pass"
            " --runner-repo-id or --runner-repo"
        )
    state = open_live(LiveGitHub(credential.RUNNER), repo=repo, runner=runner, runner_repo=ref)
    assert state.runner_repo is not None  # a named runner repo is found, or the run stops
    identity = Identity.of(state.runner_repo, top.node)
    tree, account = tree_id(identity, repo), state.account
    applying = read_plan(
        plan,
        org=login(top),
        snapshot=None,
        tree_id=tree,
        identity=None if account is None else account.id,
    )
    reading = state.read(placing(identity))
    return apply(applying, OBJECT_TYPES, reading, state.write(), root=top.node), tree, account


def _to_file(plan: Path, live_state: Path, top: Built, repo: RunnerRepo) -> Applying:
    state = from_live_state(live_state)
    github = state.github
    found = runner_repo_id(github)
    identity = None if found is None else Identity.of(found, top.node)
    tree = None if identity is None else tree_id(identity, repo)
    applying = read_plan(plan, org=login(top), snapshot=state.snapshot, tree_id=tree)
    before = dump(github)
    try:
        reading = readers(github, None if identity is None else placing(identity))
        return apply(applying, OBJECT_TYPES, reading, writers(github), root=top.node), tree, None
    finally:
        if dump(github) != before:
            write_back(github, live_state)
