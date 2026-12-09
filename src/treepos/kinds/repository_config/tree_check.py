"""A repository config's rules that need the tree: each repo it declares has a handle of its own,
and `internal` visibility is only for an enterprise's orgs, and no level above an org is built yet,
so `internal` is an error everywhere for now."""

from collections.abc import Iterator

from treepos.core.codes import Code
from treepos.core.paths import FieldPath
from treepos.framework.built import Built
from treepos.framework.handles_once import handles_once
from treepos.framework.problem import Problem
from treepos.framework.tree import TreeContext
from treepos.kinds.repository_config.spec import RepositoryConfigSpec


def tree_check(config: Built, ctx: TreeContext) -> Iterator[Problem]:
    yield from handles_once(config, "repository")
    spec: RepositoryConfigSpec = config.placed.spec
    if spec.github.visibility == "internal":
        problem = "internal visibility is only for an enterprise's orgs, and this org is in none"
        at = FieldPath(("spec", "github", "visibility"))
        yield Problem(Code.SCHEMA_INVALID, {"problem": problem}, at)
