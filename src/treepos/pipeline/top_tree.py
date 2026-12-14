"""The tree, read once, from the top file down.

The top file is the input of the top org's node, and the walk tells the top org's login to
`TopOrg` as soon as it has validated it, before it reads any ref, so a repo named on its own is
named in full in that org. Every repo but the top file's is read from GitHub, once the run has
signed in; a run against a live-state file reads none, and names no repo in full. A top file that
doesn't hold an org stops the run, its one finding saying so: nothing below it is the tree's.
"""

from dataclasses import replace

from treepos.adapters.renderer_none.renderer import NoneRenderer
from treepos.catalogue import CATALOGUE
from treepos.core.codes import Code
from treepos.core.findings import Finding
from treepos.core.outcome import Outcome
from treepos.core.paths import NodePath
from treepos.framework.built import Built
from treepos.kinds.organization.top import top_problem
from treepos.kinds.renderer.none import RENDERER_NONE
from treepos.phases.compile.reading import Reading
from treepos.phases.compile.tree import compile_tree
from treepos.pipeline.top_file import TopFile
from treepos.pipeline.top_source import TopOrg, TopSource
from treepos.ports.source import Source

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


def _an_org(read: Outcome[Built | None], top: TopFile) -> Outcome[Built | None]:
    """`read`, or none, with `top_file_invalid` its one finding, if what it holds isn't an org."""
    problem = None if read.value is None else top_problem(read.value)
    if problem is None:
        return read
    invalid = Finding(Code.TOP_FILE_INVALID, NodePath(), {"problem": problem}, file=top.file)
    return Outcome(None, (invalid,))


def _reading(source: Source) -> Reading:
    return Reading(CATALOGUE, source, {_NONE: NoneRenderer()}, default_renderer=_NONE)
