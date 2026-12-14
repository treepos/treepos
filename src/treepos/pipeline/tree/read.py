"""The tree, read once, from the top file down.

The top file holds the top org, written in it or brought in by a ref, and the walk tells its login
to `TopOrg` as soon as it has validated it, before it reads any ref in it, so a repo named on its
own is named in full in that org. Every repo but the top file's is read from GitHub, once the run
has signed in; a run against a live-state file reads none. A top object that isn't an org is no
tree, as any field refuses a kind it doesn't hold: nothing below it is the tree's.
"""

from treepos.adapters.renderer_none.renderer import NoneRenderer
from treepos.catalogue import CATALOGUE
from treepos.core.outcome import Outcome
from treepos.framework.built import Built
from treepos.kinds.organization.top import TOP
from treepos.kinds.renderer.none import RENDERER_NONE
from treepos.phases.compile.reading import Reading
from treepos.phases.compile.tree import compile_tree
from treepos.pipeline.tree.source import TopOrg, TopSource
from treepos.pipeline.tree.top_file import TopFile
from treepos.ports.source import Source

_NONE = RENDERER_NONE.name


def compile_top(top: TopFile, github: Source | None = None) -> Outcome[Built | None]:
    """The tree read from `top`, none if it holds no org; `github` reads every repo but the top
    file's, once the run has signed in."""
    org = TopOrg()
    reading = Reading(
        CATALOGUE,
        TopSource(top, github),
        {_NONE: NoneRenderer()},
        default_renderer=_NONE,
        in_full=org.in_full,
        may_make=org.may_make,
        told_top=org.told,
    )
    return compile_tree(top.file, reading, holds=TOP)
