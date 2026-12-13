"""The tree the runner file roots, compiled from the runner file's folder, and its top org.

`plan` builds it to plan; `apply` builds it to learn the org it applies to, as the runner says.
"""

from dataclasses import dataclass, replace

from treepos.adapters.renderer_none.renderer import NoneRenderer
from treepos.catalogue import CATALOGUE
from treepos.core.codes import Code
from treepos.core.findings import Finding
from treepos.core.paths import NodePath
from treepos.framework.built import Built
from treepos.kinds.renderer.none import RENDERER_NONE
from treepos.kinds.runner import held
from treepos.kinds.runner.file import file_problem
from treepos.phases.compile.reading import Reading
from treepos.phases.compile.tree import compile_tree
from treepos.phases.reconcile import holds
from treepos.pipeline.runner_folder import RunnerFolder
from treepos.pipeline.runner_source import OtherRepos, RunnerSource


@dataclass(frozen=True)
class RunnerTree:
    tree: Built | None  # none where `compile_runner` says
    findings: tuple[Finding, ...]

    @property
    def top(self) -> Built | None:
        """The top org, if it was read and the runner is used."""
        return None if self.tree is None else held.top(self.tree)


def compile_runner(folder: RunnerFolder, github: OtherRepos | None = None) -> RunnerTree:
    """The tree the runner file roots, if it holds a runner and no policy holds the runner's node;
    `github` reads every repo but the runner's folder, once the run has signed in."""
    source = RunnerSource(folder, github)
    none = RENDERER_NONE.name
    renderers = {none: NoneRenderer()}
    reading = Reading(CATALOGUE, source, renderers, default_renderer=none)
    if github is not None:
        reading = replace(reading, in_full=github.in_full, may_make=github.may_make)
    compiled = compile_tree(folder.file, reading, file_node=NodePath())
    tree = compiled.value
    problem = None if tree is None else file_problem(tree)
    if problem is None:
        return RunnerTree(None if _policy_holds(compiled.findings) else tree, compiled.findings)
    wrong = Finding(Code.RUNNER_OBJECT_INVALID, NodePath(), {"problem": problem}, file=folder.file)
    return RunnerTree(None, (*compiled.findings, wrong))


def _policy_holds(findings: tuple[Finding, ...]) -> bool:
    """Whether a policy holds the runner's node, which holds everything written in the runner
    file, so the runner isn't used. Any other finding there may be about a file in another repo,
    which the run reads once it has signed in."""
    return Code.POLICY_VIOLATION in holds.held(findings).get(NodePath(), ())
