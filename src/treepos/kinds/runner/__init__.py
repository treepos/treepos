"""`runner`: the root of resolution, holding the top object, in place or by a ref, and the
runner's settings."""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.runner.spec import RunnerSpec
from treepos.kinds.runner.tree_check import tree_check

RUNNER = Kind(
    name="runner",
    role=Role.OBJECT,
    model=RunnerSpec,
    versions=(
        Version(
            line="0.1",
            spec=RunnerSpec,
            accepts={"top": {"organization": ("0.1",)}, "credential": {"credential": ("0.1",)}},
        ),
        Version(  # takes organization 0.2
            line="0.2",
            spec=RunnerSpec,
            accepts={
                "top": {"organization": ("0.1", "0.2")},
                "credential": {"credential": ("0.1",)},
            },
        ),
    ),
    tree_check=tree_check,
)
