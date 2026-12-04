"""`runner`: the root of resolution, holding the top object, in place or by a ref, and the
runner's settings."""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.runner.spec_0_1 import RunnerSpec0_1
from treepos.kinds.runner.tree_check import tree_check

RUNNER = Kind(
    name="runner",
    role=Role.OBJECT,
    model=RunnerSpec0_1,
    versions=(
        Version(
            line="0.1",
            spec=RunnerSpec0_1,
            accepts={"top": {"organization": ("0.1",)}, "credential": {"credential": ("0.1",)}},
        ),
        Version(  # takes organization 0.2
            line="0.2",
            spec=RunnerSpec0_1,
            accepts={
                "top": {"organization": ("0.1", "0.2")},
                "credential": {"credential": ("0.1",)},
            },
        ),
    ),
    tree_check=tree_check,
)
