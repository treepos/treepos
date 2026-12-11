"""What compile reads files with: the catalogue, the source, the renderers by kind, the one a ref
naming none is read with, and which repos are in the tree's org, once it's known."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass

from treepos.framework.catalogue import Catalogue
from treepos.ports.renderer import Renderer
from treepos.ports.source import Source


@dataclass(frozen=True)
class Reading:
    catalogue: Catalogue
    source: Source
    renderers: Mapping[str, Renderer]  # by the renderer kind a ref names
    default_renderer: str  # the renderer kind for a ref naming none, until the runner's is read
    # Whether a repo, as the source names it, is in the tree's org, so one the tree could make.
    in_tree_org: Callable[[str], bool] = lambda repo: False
