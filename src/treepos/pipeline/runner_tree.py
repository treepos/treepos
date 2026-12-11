"""The tree the runner file roots, compiled from the runner file's folder, and its top org.

`plan` builds it to plan; `apply` builds it to learn the org it applies to, as the runner says.
"""

from dataclasses import dataclass, replace

from treepos.adapters.renderer_none.renderer import NoneRenderer
from treepos.catalogue import CATALOGUE
from treepos.core.codes import Code
from treepos.core.findings import Finding
from treepos.core.paths import FieldPath, NodePath
from treepos.framework.built import Built
from treepos.kinds.organization.spec import OrganizationSpec
from treepos.kinds.renderer.none import RENDERER_NONE
from treepos.kinds.runner.spec import RunnerSpec
from treepos.phases.compile.reading import Reading
from treepos.phases.compile.tree import compile_tree
from treepos.pipeline.runner_folder import RunnerFolder
from treepos.pipeline.runner_source import OtherRepos, RunnerSource


@dataclass(frozen=True)
class RunnerTree:
    tree: Built | None  # none when the runner file couldn't be read as a runner
    findings: tuple[Finding, ...]

    @property
    def top(self) -> Built | None:
        """The top org, if it was read."""
        return None if self.tree is None else self.tree.child(FieldPath(("top",)))


def compile_runner(folder: RunnerFolder, github: OtherRepos | None = None) -> RunnerTree:
    """The tree the runner file roots, if it holds a runner; `github` reads every repo but the
    runner's folder, once the run has signed in."""
    source = RunnerSource(folder, github)
    none = RENDERER_NONE.name
    renderers = {none: NoneRenderer()}
    reading = Reading(CATALOGUE, source, renderers, default_renderer=none)
    if github is not None:
        reading = replace(reading, in_tree_org=github.in_org)
    compiled = compile_tree(folder.file, reading, file_node=NodePath())
    tree = compiled.value
    if tree is not None and tree.wrapped_by:
        problem = "the runner file holds the runner, never a policy around it: wrap its top instead"
        wrong = Finding(
            Code.RUNNER_OBJECT_INVALID, NodePath(), {"problem": problem}, file=folder.file
        )
        return RunnerTree(None, (*compiled.findings, wrong))
    if tree is None or tree.placed.definition.name == "runner":
        return RunnerTree(tree, compiled.findings)
    problem = f"the runner file holds {tree.placed.definition.name}, not runner"
    wrong = Finding(Code.RUNNER_OBJECT_INVALID, NodePath(), {"problem": problem}, file=folder.file)
    return RunnerTree(None, (*compiled.findings, wrong))


def tree_id(runner: Built) -> str:
    """The tree's ID, which the runner object declares and its marks name."""
    spec: RunnerSpec = runner.placed.spec
    return spec.tree


def login(top: Built) -> str:
    """The top org's login."""
    spec = top.placed.spec
    if not isinstance(spec, OrganizationSpec):  # the runner holds an organization
        raise TypeError(f"the runner's top is {top.placed.definition.name}, not an organization")
    return spec.github.login
