"""The tree, read from the top file: its top org alone first, then the whole tree, once.

A run needs the top org before it reads the tree: an App signs in for it, a repo named on its own
is named in full in it, and the top file is its node's input. So `top_org` reads the top file
alone, following no ref, and a top file that doesn't hold an org that can be read stops the run
there, its findings saying why. `compile_top` then reads the tree from the top file down, every
other repo from GitHub once the run has signed in.
"""

from dataclasses import dataclass, replace

from treepos.adapters.renderer_none.renderer import NoneRenderer
from treepos.catalogue import CATALOGUE
from treepos.core.codes import Code
from treepos.core.files import FileAt
from treepos.core.findings import Finding
from treepos.core.outcome import Outcome
from treepos.core.paths import NodePath
from treepos.framework.built import Built
from treepos.kinds.organization.top import top_problem
from treepos.kinds.renderer.none import RENDERER_NONE
from treepos.phases.compile.read import read_file
from treepos.phases.compile.reading import Reading
from treepos.phases.compile.tree import compile_tree
from treepos.pipeline.top_file import TopFile
from treepos.pipeline.top_source import OtherRepos, TopSource
from treepos.ports.source import Source, SourceError

_NONE = RENDERER_NONE.name


@dataclass(frozen=True)
class TopOrg:
    org: Built | None  # none when the top file doesn't hold an org that can be read
    findings: tuple[Finding, ...]  # why there's none


def top_org(top: TopFile) -> TopOrg:
    """The org the top file holds, read alone: none, with the findings that say why, where it
    holds none that can be read."""
    reading = _reading(_OnlyTheTopFile(top))
    read = read_file(top.file, reading, renderer=_NONE, within=NodePath(), file_node=NodePath())
    if read.value is None:
        return TopOrg(None, read.findings)  # the org's own: none of its refs is read
    problem = top_problem(read.value)
    if problem is None:
        return TopOrg(read.value, ())
    invalid = Finding(Code.TOP_FILE_INVALID, NodePath(), {"problem": problem}, file=top.file)
    return TopOrg(None, (invalid,))


def compile_top(
    top: TopFile, node: NodePath, github: OtherRepos | None = None
) -> Outcome[Built | None]:
    """The tree read from `top`, the input of `node`, the top org's; `github` reads every repo but
    the top file's, once the run has signed in."""
    reading = _reading(TopSource(top, github))
    if github is not None:
        reading = replace(reading, in_full=github.in_full, may_make=github.may_make)
    return compile_tree(top.file, reading, file_node=node)


def _reading(source: Source) -> Reading:
    return Reading(CATALOGUE, source, {_NONE: NoneRenderer()}, default_renderer=_NONE)


class _OnlyTheTopFile:
    """The top file, from disk, and no other."""

    def __init__(self, top: TopFile) -> None:
        self._top = top.file
        self._source = TopSource(top)

    def read(self, at: FileAt) -> str:
        if at != self._top:
            raise SourceError(f"{at} isn't read until the run has signed in")
        return self._source.read(at)
