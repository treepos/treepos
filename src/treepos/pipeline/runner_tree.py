"""The tree the runner file roots, compiled from the runner file's folder, and its top org, and
whether any of it below the runner file was read through a ref, from the folder.

`plan` builds it to plan; `apply` builds it to learn the org it applies to, as the runner says.
"""

from dataclasses import dataclass

from treepos.adapters.local_source import LocalSource
from treepos.adapters.renderer_none.renderer import NoneRenderer
from treepos.catalogue import CATALOGUE
from treepos.core.codes import Code
from treepos.core.files import FileAt
from treepos.core.findings import Finding
from treepos.core.paths import FieldPath, NodePath
from treepos.framework.built import Built
from treepos.framework.identity import Identity
from treepos.kinds.organization.spec import OrganizationSpec
from treepos.kinds.runner.spec import RunnerSpec
from treepos.phases.compile.reading import Reading
from treepos.phases.compile.tree import compile_tree
from treepos.pipeline.runner_folder import RunnerFolder


@dataclass(frozen=True)
class RunnerTree:
    tree: Built | None  # none when the runner file couldn't be read as a runner
    findings: tuple[Finding, ...]

    @property
    def top(self) -> Built | None:
        """The top org, if it was read."""
        return None if self.tree is None else self.tree.child(FieldPath(("top",)))


def compile_runner(folder: RunnerFolder) -> RunnerTree:
    """The tree the runner file roots, if it holds a runner."""
    source = LocalSource({(folder.file.repo, folder.file.revision): folder.path})
    reading = Reading(CATALOGUE, source, {"renderer/none": NoneRenderer()})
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


def read_from_folders(top: Built, runner: FileAt) -> bool:
    """Whether anything at or below `top` was read through a ref from a local folder standing in
    for a repo, rather than from the runner file: what makes a result a preview."""
    if top.file is not None and top.file != runner:
        return True
    pieces = (*top.wrapped_by, *(child.built for child in top.children))
    return any(read_from_folders(piece, runner) for piece in pieces)


def identity(runner: Built, top: Built) -> Identity:
    """The tree's identity: the ID the runner object declares, its top node's too."""
    spec: RunnerSpec = runner.placed.spec
    return Identity(spec.tree, top.node)


def login(top: Built) -> str:
    """The top org's login."""
    spec = top.placed.spec
    if not isinstance(spec, OrganizationSpec):  # the runner holds an organization, and only 0.1
        raise TypeError(f"the runner's top is {top.placed.definition.name}, not organization 0.1")
    return spec.github.login
