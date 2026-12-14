"""The tree, read once, from the top file down.

The top file holds the top org, written in it or brought in by a ref. Every repo but the top file's
is read from GitHub, named as written, once the run has signed in; a run against a live-state file
reads none. A top object that isn't an org is no tree, as any field refuses a kind it doesn't hold:
nothing below it is the tree's.
"""

from treepos.adapters.renderer_none.renderer import NoneRenderer
from treepos.catalogue import CATALOGUE
from treepos.core.outcome import Outcome
from treepos.framework.built import Built
from treepos.kinds.organization.top import TOP
from treepos.kinds.renderer.none import RENDERER_NONE
from treepos.phases.compile.reading import Reading
from treepos.phases.compile.tree import compile_tree
from treepos.pipeline.tree.source import TopSource
from treepos.pipeline.tree.top_file import TopFile
from treepos.ports.source import Source

_NONE = RENDERER_NONE.name


def compile_top(top: TopFile, github: Source | None = None) -> Outcome[Built | None]:
    """The tree read from `top`, none if it holds no org; `github` reads every repo but the top
    file's, once the run has signed in."""
    reading = Reading(CATALOGUE, TopSource(top, github), {_NONE: NoneRenderer()}, _NONE)
    return compile_tree(top.file, reading, holds=TOP)
