"""A repository config's rules that need the tree: each repo it declares has a handle of its own,
and its visibility is one GitHub lets a repo of the tree's org have. No level above an org is built
yet, so the org is in no enterprise."""

from collections.abc import Iterator

from treepos.core.codes import Code
from treepos.core.paths import FieldPath
from treepos.framework.built import Built
from treepos.framework.handles_once import handles_once
from treepos.framework.problem import Problem
from treepos.framework.tree import TreeContext
from treepos.github.repository.visibility import refused
from treepos.kinds.repository_config.spec import RepositoryConfigSpec


def tree_check(config: Built, ctx: TreeContext) -> Iterator[Problem]:
    yield from handles_once(config, "repository")
    spec: RepositoryConfigSpec = config.placed.spec
    problem = refused(spec.github.visibility, in_enterprise=False)
    if problem is not None:
        at = FieldPath(("spec", "github", "visibility"))
        yield Problem(Code.SCHEMA_INVALID, {"problem": problem}, at)
