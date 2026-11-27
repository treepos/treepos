"""Running `plan`: compile the tree from the runner file, then plan it against live state.

Live state is read from a live-state file, the in-memory GitHub's, until the GitHub adapter is
built. With the runner repo read from its folder, every result is a preview, never applied.
"""

from dataclasses import dataclass
from pathlib import Path

from treepos.adapters.local_source import LocalSource
from treepos.adapters.renderer_none.renderer import NoneRenderer
from treepos.catalogue import CATALOGUE, OBJECT_TYPES
from treepos.core.codes import Code
from treepos.core.findings import Finding
from treepos.core.paths import FieldPath, NodePath
from treepos.framework.built import Built
from treepos.kinds.organization.spec import OrganizationSpec
from treepos.phases.compile.reading import Reading
from treepos.phases.compile.tree import compile_tree
from treepos.phases.desired.runner import desired
from treepos.phases.observe.runner import observe
from treepos.phases.reconcile.plan import Plan
from treepos.phases.reconcile.runner import reconcile
from treepos.pipeline.memory_github import from_live_state, readers
from treepos.pipeline.plan.runner_repo import RunnerRepo, runner_repo

PREVIEW = ("sources",)  # the runner repo is read from a local folder


@dataclass(frozen=True)
class PlanRun:
    findings: tuple[Finding, ...]
    plan: Plan | None  # none when the tree couldn't be read as far as its org
    preview: tuple[str, ...]  # every reason it's a preview, as the result format names them
    sources: tuple[tuple[str, str], ...] = ()  # each repo read from a local folder, and the folder


def run_plan(runner: Path, *, live_state: Path) -> PlanRun:
    """The plan for the tree `runner` roots; a `BootstrapError` if the run can't start."""
    repo = runner_repo(runner)
    github = from_live_state(live_state)
    sources = ((repo.file.repo, str(repo.folder)),)
    tree, findings = _compiled(repo)
    top = None if tree is None else tree.child(FieldPath(("top",)))
    if tree is None or top is None:
        return PlanRun(findings, None, PREVIEW, sources)
    observed = observe(_login(top), readers(github), root=top.node)
    found = (*findings, *observed.findings)
    reconciled = reconcile(desired(tree), observed.value, OBJECT_TYPES, findings=found)
    return PlanRun((*found, *reconciled.findings), reconciled.value, PREVIEW, sources)


def _login(top: Built) -> str:
    spec = top.placed.spec
    if not isinstance(spec, OrganizationSpec):  # the runner holds an organization, and only 0.1
        raise TypeError(f"the runner's top is {top.placed.definition.name}, not organization 0.1")
    return spec.github.login


def _compiled(repo: RunnerRepo) -> tuple[Built | None, tuple[Finding, ...]]:
    """The tree the runner file roots, if it holds a runner."""
    source = LocalSource({(repo.file.repo, repo.file.revision): repo.folder})
    reading = Reading(CATALOGUE, source, {"renderer/none": NoneRenderer()})
    compiled = compile_tree(repo.file, reading, file_node=NodePath())
    tree = compiled.value
    if tree is None or tree.placed.definition.name == "runner":
        return tree, compiled.findings
    problem = f"the runner file holds {tree.placed.definition.name}, not runner"
    wrong = Finding(Code.RUNNER_OBJECT_INVALID, NodePath(), {"problem": problem}, file=repo.file)
    return None, (*compiled.findings, wrong)
