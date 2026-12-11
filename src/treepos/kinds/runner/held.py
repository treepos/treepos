"""What a runner object holds that a run reads before anything else: the tree's ID, the
credential it signs in with, and its top object."""

from treepos.core.paths import FieldPath
from treepos.framework.built import Built
from treepos.kinds.runner.spec import RunnerSpec

_CREDENTIAL = FieldPath(("credential",))
_TOP = FieldPath(("top",))


def tree_id(runner: Built) -> str:
    """The tree's ID, which the runner object declares and its marks name."""
    spec: RunnerSpec = runner.placed.spec
    return spec.tree


def credential(runner: Built) -> Built | None:
    """The runner's credential, if it declares one that was built."""
    return runner.child(_CREDENTIAL)


def top(runner: Built) -> Built | None:
    """The runner's top object, if it was built."""
    return runner.child(_TOP)
