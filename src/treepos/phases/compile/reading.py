"""What compile reads files with: the catalogue, the source, the renderers by kind, the one a ref
naming none is read with, how a repo named on its own is named in full and which repos the tree
may make, and who's told the top file's object as soon as it's validated, before any ref in it is
read, as what names repos in full may need to know it."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from treepos.framework.catalogue import Catalogue
from treepos.framework.parts import InFull
from treepos.framework.placed import Placed
from treepos.ports.renderer import Renderer
from treepos.ports.source import Source


@dataclass(frozen=True)
class Reading:
    catalogue: Catalogue
    source: Source
    renderers: Mapping[str, Renderer]  # by the renderer kind a ref names
    default_renderer: str  # the renderer kind for a ref naming none
    # How a repo named on its own is named in full, for a ref's kind; and whether a repo the source
    # can't find, as it names it, is one the tree may make.
    in_full: InFull | None = None
    may_make: Callable[[str], bool] = lambda repo: False
    # Told the top file's object once it's validated, before any ref in it, or below it, is read.
    told_top: Callable[[Placed[Any]], None] = lambda top: None
