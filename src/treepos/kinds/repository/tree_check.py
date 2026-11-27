"""A repository's rules that need what it holds: its config's handle is its own, so the config
can't be another repo's, and its config declares no repo of its name, so the repo's existence
stays with whoever declares it (I3)."""

from collections.abc import Iterator

from treepos.core.codes import Code
from treepos.core.paths import FieldPath
from treepos.framework.built import Built
from treepos.framework.problem import Problem
from treepos.framework.tree import TreeContext

CONFIG = FieldPath(("config",))


def tree_check(repository: Built, ctx: TreeContext) -> Iterator[Problem]:
    config = repository.child(CONFIG)
    if config is not None and config.placed.handle != repository.placed.handle:
        problem = (
            f"the repo's config is {config.placed.handle}, not {repository.placed.handle}: a"
            " config's handle is its repo's"
        )
        yield Problem(Code.SCHEMA_INVALID, {"problem": problem}, FieldPath(("spec", "config")))
    name = repository.placed.spec.github.name.lower()
    for declared in () if config is None else config.children:
        inner = declared.built
        if (
            inner.placed.definition.name == "repository"
            and inner.placed.spec.github.name.lower() == name
        ):
            problem = f"the repo's config declares the repo {inner.placed.spec.github.name} itself"
            at = FieldPath(("spec", "config", "spec", *declared.at.parts))
            yield Problem(Code.SCHEMA_INVALID, {"problem": problem}, at)
