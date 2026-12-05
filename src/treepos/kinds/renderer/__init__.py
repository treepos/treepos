"""`renderer`: how a ref's file becomes one value."""

from treepos.framework.kind import Kind, Role
from treepos.kinds.renderer.spec import RendererSpec

RENDERER = Kind(
    name="renderer",
    role=Role.CONTRACT,
    spec=RendererSpec,
)
