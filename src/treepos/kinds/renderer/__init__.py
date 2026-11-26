"""`renderer`: how a ref's file becomes one value."""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.renderer.spec import RendererSpec

RENDERER = Kind(
    name="renderer",
    role=Role.CONTRACT,
    model=RendererSpec,
    versions=(Version(line="0.1", spec=RendererSpec),),
)
