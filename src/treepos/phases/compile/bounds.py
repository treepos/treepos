"""Every pass-through's checks across its own subtree, through its `subtree_bounds`, knowing the
nodes held already."""

from collections.abc import Iterator

from treepos.core.findings import Finding
from treepos.core.paths import NodePath
from treepos.framework.built import Built
from treepos.phases.compile.lines import line_of


def check_subtree_bounds(tree: Built, held: frozenset[NodePath]) -> tuple[Finding, ...]:
    """Every pass-through's checks across its subtree; `held` are the nodes findings hold."""
    return tuple(_subtrees(tree, held))


def _subtrees(built: Built, held: frozenset[NodePath]) -> Iterator[Finding]:
    for wrapper in built.wrapped_by:
        kind = wrapper.placed.definition.kind
        if kind.subtree_bounds is not None:
            for about, problem in kind.subtree_bounds(wrapper, built, held):
                at = about.at / problem.at
                line = line_of(at, about.lines)
                yield Finding(problem.code, about.file_node, problem.params, at, about.file, line)
    for child in built.children:
        yield from _subtrees(child.built, held)
