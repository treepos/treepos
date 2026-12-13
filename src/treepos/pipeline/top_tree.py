"""The tree, read once, from the top file down, and the top file's org read alone, for apply.

The top file is the input of the top org's node, and the walk tells the top org's login to
`TopOrg` as soon as it has validated it, before it reads any ref, so a repo named on its own is
named in full in that org. Every repo but the top file's is read from GitHub, once the run has
signed in; a run against a live-state file reads none, and names no repo in full. A top file that
doesn't hold an org stops the run, its one finding saying so: nothing below it is the tree's.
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
from treepos.pipeline.top_source import TopOrg, TopSource
from treepos.ports.source import Source, SourceError

_NONE = RENDERER_NONE.name


def compile_top(top: TopFile, github: Source | None = None) -> Outcome[Built | None]:
    """The tree read from `top`, none if it holds no org; `github` reads every repo but the top
    file's, once the run has signed in."""
    reading = _reading(TopSource(top, github))
    if github is not None:
        org = TopOrg()
        reading = replace(reading, in_full=org.in_full, may_make=org.may_make, told_top=org.told)
    compiled = compile_tree(top.file, reading)
    return _an_org(compiled, top)


@dataclass(frozen=True)
class OrgRead:
    org: Built | None  # none when the top file doesn't hold an org that can be read
    findings: tuple[Finding, ...]  # why there's none


def top_org(top: TopFile) -> OrgRead:
    """The org the top file holds, read alone, following no ref, as apply reads it: none, with the
    findings that say why, where it holds none that can be read."""
    reading = _reading(_OnlyTheTopFile(top))
    read = read_file(top.file, reading, renderer=_NONE, within=NodePath(), file_node=None)
    if read.value is None:
        return OrgRead(None, read.findings)  # the org's own: none of its refs is read
    org = _an_org(read, top)
    return OrgRead(org.value, () if org.value is not None else org.findings)


def _an_org(read: Outcome[Built | None], top: TopFile) -> Outcome[Built | None]:
    """`read`, or none, with `top_file_invalid` its one finding, if what it holds isn't an org."""
    problem = None if read.value is None else top_problem(read.value)
    if problem is None:
        return read
    invalid = Finding(Code.TOP_FILE_INVALID, NodePath(), {"problem": problem}, file=top.file)
    return Outcome(None, (invalid,))


def _reading(source: Source) -> Reading:
    return Reading(CATALOGUE, source, {_NONE: NoneRenderer()}, default_renderer=_NONE)


class _OnlyTheTopFile:
    """The top file, from disk, and no other."""

    def __init__(self, top: TopFile) -> None:
        self._top = top.file
        self._source = TopSource(top)

    def read(self, at: FileAt) -> str:
        if at != self._top:
            raise SourceError(f"{at} isn't read: apply reads the top file alone")
        return self._source.read(at)
