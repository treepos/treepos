"""A policy's rule on itself, which the validator's static pass checks: its handle is unique among
the policies of the node it stands in.
"""

from collections.abc import Iterator

from treepos.core.codes import Code
from treepos.core.paths import FieldPath
from treepos.framework.built import Built
from treepos.framework.problem import Problem
from treepos.framework.tree import TreeContext


def tree_check(policy: Built, ctx: TreeContext) -> Iterator[Problem]:
    for other in ctx.of_kind("policy"):
        if (
            other is not policy
            and other.node == policy.node
            and other.placed.handle == policy.placed.handle
        ):
            problem = (
                f"policy {policy.placed.handle} is written twice in {policy.node}: a policy's"
                " handle is unique in its node"
            )
            yield Problem(Code.DUPLICATE_ENTRY, {"problem": problem}, FieldPath(("handle",)))
            break
