"""A repository config's rules that need the tree: `internal` visibility only in an enterprise's
orgs, and no level above an org is built yet, so `internal` is an error everywhere for now.

A repo a repo's config declares is in a node its repo backs, whose ID is that repo's, which only
GitHub knows; until nested repo nodes are built, declaring one is an error, which holds the node.
"""

from collections.abc import Iterator

from treepos.core.codes import Code
from treepos.core.paths import FieldPath
from treepos.framework.built import Built
from treepos.framework.problem import Problem
from treepos.framework.tree import TreeContext
from treepos.kinds.repository_config.spec import RepositoryConfigSpec


def tree_check(config: Built, ctx: TreeContext) -> Iterator[Problem]:
    spec: RepositoryConfigSpec = config.placed.spec
    if spec.github.visibility == "internal":
        problem = "internal visibility is only for an enterprise's orgs, and this org is in none"
        at = FieldPath(("spec", "github", "visibility"))
        yield Problem(Code.SCHEMA_INVALID, {"problem": problem}, at)
    if spec.repositories:
        problem = "a repo's config declaring repos comes with nested repo nodes, not built yet"
        yield Problem(
            Code.SCHEMA_INVALID, {"problem": problem}, FieldPath(("spec", "repositories"))
        )
