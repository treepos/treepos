"""What the runner file holds: a runner, never wrapped, since the policies that bound a tree wrap
its top."""

from treepos.framework.built import Built
from treepos.kinds.runner.spec import RunnerSpec


def file_problem(tree: Built) -> str | None:
    """What's wrong with `tree`, the tree the runner file roots, if it isn't a runner held alone."""
    if tree.wrapped_by:
        return "the runner file holds the runner, never a policy around it: wrap its top instead"
    if not isinstance(tree.placed.spec, RunnerSpec):
        return f"the runner file holds {tree.placed.definition.name}, not runner"
    return None
