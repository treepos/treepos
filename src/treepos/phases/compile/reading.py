"""What compile reads files with: the catalogue, the source, and the renderers by kind."""

from collections.abc import Mapping
from dataclasses import dataclass

from treepos.framework.catalogue import Catalogue
from treepos.ports.renderer import Renderer
from treepos.ports.source import Source


@dataclass(frozen=True)
class Reading:
    catalogue: Catalogue
    source: Source
    renderers: Mapping[str, Renderer]  # by the renderer kind a ref names, such as renderer/none
    default_renderer: str = "renderer/none"  # for a ref naming none, until the runner's is read
