"""What compile reads files with: the catalogue, the source, the renderers by kind, the one a ref
naming none is read with, and, once the top org is known, how a repo named on its own is named in
full and which repos the tree may make."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass

from treepos.framework.catalogue import Catalogue
from treepos.framework.parts import InFull
from treepos.ports.renderer import Renderer
from treepos.ports.source import Source


@dataclass(frozen=True)
class Reading:
    catalogue: Catalogue
    source: Source
    renderers: Mapping[str, Renderer]  # by the renderer kind a ref names
    default_renderer: str  # the renderer kind for a ref naming none
    # How a repo named on its own is named in full, for a ref's kind; and whether a repo the source
    # can't find, as it names it, is one the tree may make. Neither is known until the run has
    # signed in to GitHub, for the top org.
    in_full: InFull | None = None
    may_make: Callable[[str], bool] = lambda repo: False
