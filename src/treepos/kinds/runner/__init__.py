"""`runner`: the root of resolution, holding the top object, in place or by a ref, and the
runner's settings."""

from treepos.framework.kind import Kind, Role
from treepos.kinds.runner.spec import RunnerSpec
from treepos.kinds.runner.tree_check import tree_check

RUNNER = Kind(
    name="runner",
    role=Role.OBJECT,
    spec=RunnerSpec,
    tree_check=tree_check,
)
