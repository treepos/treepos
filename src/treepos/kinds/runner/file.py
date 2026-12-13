"""What the runner file holds: a runner."""

from treepos.framework.built import Built
from treepos.kinds.runner.spec import RunnerSpec


def file_problem(tree: Built) -> str | None:
    """What's wrong with `tree`, the tree the runner file roots, if it isn't a runner."""
    if not isinstance(tree.placed.spec, RunnerSpec):
        return f"the runner file holds {tree.placed.definition.name}, not runner"
    return None
