"""`renderer/none`: the file parsed as strict YAML 1.2, with nothing executed."""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.renderer.none.spec_0_1 import NoneRendererSpec0_1

RENDERER_NONE = Kind(
    name="renderer/none",
    role=Role.VALUE,
    model=NoneRendererSpec0_1,
    versions=(Version(line="0.1", spec=NoneRendererSpec0_1, contract="0.1"),),
)
