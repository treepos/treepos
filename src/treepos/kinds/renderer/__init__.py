"""`renderer`: how a ref's file becomes one value."""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.renderer.spec_0_1 import RendererSpec0_1

RENDERER = Kind(
    name="renderer",
    role=Role.CONTRACT,
    model=RendererSpec0_1,
    versions=(Version(line="0.1", spec=RendererSpec0_1),),
)
