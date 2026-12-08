"""A repository config's rule that needs the tree: `internal` visibility only in an enterprise's
orgs, and no level above an org is built yet, so `internal` is an error everywhere for now."""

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
