"""What compile reads files with: the catalogue, the source, the renderers by kind, and the one a
ref naming none is read with."""

from collections.abc import Mapping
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
