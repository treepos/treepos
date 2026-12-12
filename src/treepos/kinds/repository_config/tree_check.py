"""A repository config's rule that treepos sets: `internal` visibility isn't supported yet. GitHub
gives it only to an enterprise's orgs, and treepos reads no enterprise, so it can't plan one."""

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
        problem = (
            "internal visibility isn't supported yet: GitHub gives it only to an enterprise's orgs,"
            " and treepos reads no enterprise"
        )
        yield Problem(
            Code.SCHEMA_INVALID, {"problem": problem}, FieldPath(("spec", "github", "visibility"))
        )
