"""`renderer/none`: the file parsed as strict YAML 1.2, with nothing executed."""

from treepos.framework.kind import Kind, Role
from treepos.kinds.renderer.none.spec import NoneRendererSpec

RENDERER_NONE = Kind(
    name="renderer/none",
    role=Role.VALUE,
    spec=NoneRendererSpec,
)
