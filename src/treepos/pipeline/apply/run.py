"""Running `apply`: a plan read back and applied to the live-state file it was planned against.

The runner is read for the org the plan applies to, as the runner says, and the plan is refused,
a `BootstrapError`, unless it may be applied to that file. Whenever applying changed the state,
even partway through, it's written back over the file, so the next plan reads what's there; a
refused plan, or one whose every operation was skipped, leaves the file as it was. The result
reports apply's own findings: the tree's were the plan's. Repos are read for the tree whose runner
repo the file names. Live GitHub and the credential come
with the GitHub adapter.
"""

from dataclasses import dataclass
from pathlib import Path

from treepos.adapters.memory_github.live_state import dump
from treepos.catalogue import OBJECT_TYPES
from treepos.core.findings import Finding
from treepos.framework.identity import Identity
from treepos.github.repository.placing import placing
from treepos.phases.apply.runner import Applied, apply
from treepos.pipeline.apply.plan_file import read_plan
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.memory_github import (
    from_live_state,
    readers,
    runner_repo_id,
    write_back,
    writers,
)
from treepos.pipeline.preview import SOURCES
from treepos.pipeline.runner_repo import runner_repo
from treepos.pipeline.runner_tree import compile_runner, login, read_from_folders


@dataclass(frozen=True)
class ApplyRun:
    findings: tuple[Finding, ...]
    applied: Applied
    preview: tuple[str, ...]
    sources: tuple[tuple[str, str], ...]


def run_apply(plan: Path, *, runner: Path, live_state: Path) -> ApplyRun:
    """`plan` applied to the live state; a `BootstrapError` if it can't be."""
    repo = runner_repo(runner)
    compiled = compile_runner(repo)
    top = compiled.top
    if top is None:
        why = "; ".join(finding.summary for finding in compiled.findings) or "it has no top"
        raise BootstrapError(f"the runner object can't be read, so nor can its org: {why}")
    state = from_live_state(live_state)
    applying = read_plan(plan, org=login(top), snapshot=state.snapshot)
    github = state.github
    before = dump(github)
    try:
        found = runner_repo_id(github)
        placed = None if found is None else placing(Identity.of(found, top.node))
        reading = readers(github, placed)
        outcome = apply(applying, OBJECT_TYPES, reading, writers(github), root=top.node)
    finally:
        if dump(github) != before:
            write_back(github, live_state)
    local = read_from_folders(top, repo.file)
    sources = (repo.source,) if local else ()
    return ApplyRun(outcome.findings, outcome.value, (SOURCES,) if local else (), sources)
