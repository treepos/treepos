"""The runner's rule that needs its top read: `top` is in the runner repo itself, written in place
in the runner file or through a ref to a file there, as any held object may be.

In another repo, or another revision of the runner repo, the top is `runner_object_invalid`, which
stops the run, since everything below is resolved from it.
"""

from collections.abc import Iterator

from treepos.core.codes import Code
from treepos.core.paths import FieldPath
from treepos.framework.built import Built
from treepos.framework.problem import Problem
from treepos.framework.tree import TreeContext

TOP = FieldPath(("top",))


def tree_check(runner: Built, ctx: TreeContext) -> Iterator[Problem]:
    top = runner.child(TOP)
    if top is None or top.file is None or runner.file is None:
        return  # not built, which its own finding says
    at = FieldPath(("spec", "top"))
    if top.file.repo != runner.file.repo:
        problem = f"top's file is in the runner repo itself, not {top.file.repo}"
        yield Problem(Code.RUNNER_OBJECT_INVALID, {"problem": problem}, at)
    elif top.file.revision != runner.file.revision:
        problem = f"top's file is read at the runner's own revision, not as {top.file}"
        yield Problem(Code.RUNNER_OBJECT_INVALID, {"problem": problem}, at)
