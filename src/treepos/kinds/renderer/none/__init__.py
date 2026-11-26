"""`renderer/none`: the file parsed as strict YAML 1.2, with nothing executed."""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.renderer.none.spec import NoneRendererSpec

RENDERER_NONE = Kind(
    name="renderer/none",
    role=Role.VALUE,
    model=NoneRendererSpec,
    versions=(Version(line="0.1", spec=NoneRendererSpec, contract="0.1"),),
)
