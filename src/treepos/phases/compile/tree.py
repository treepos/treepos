"""Compiling the tree: the top file read, then every tree check and every pass-through's checks
across its subtree run once the tree is built. Every holder's objects have a handle of their own per
kind, for every kind, which no kind has to ask for (`handles_once`)."""

from collections.abc import Iterator

from treepos.core.codes import Code, Effect
from treepos.core.files import FileAt
from treepos.core.findings import Finding
from treepos.core.outcome import Outcome
from treepos.core.paths import NodePath
from treepos.framework.built import Built
from treepos.framework.handles_once import handles_once
from treepos.framework.holds import Holds
from treepos.framework.tree import TreeContext
from treepos.phases.compile.bounds import check_subtree_bounds
from treepos.phases.compile.lines import line_of
from treepos.phases.compile.read import read_file
from treepos.phases.compile.reading import Reading
from treepos.phases.compile.walk import not_held


def compile_tree(
    top: FileAt,
    reading: Reading,
    *,
    file_node: NodePath | None = None,
    holds: Holds | None = None,
) -> Outcome[Built | None]:
    """The tree whose top object `top` holds, written in it or brought in by a ref, which takes
    what `holds` says, built and checked; `top` is the input of `file_node`, or, by default, of the
    node its object is. The top object is told to `reading.told_top` once it's validated. One of
    a kind `holds` doesn't take is no tree, its one finding the mismatch any field gives."""
    read = read_file(
        top,
        reading,
        renderer=reading.default_renderer,
        within=NodePath(),
        file_node=file_node,
        holds=holds,
        told=reading.told_top,
    )
    if read.value is None:
        return read
    if holds is not None and (problem := not_held(holds, read.value.placed.definition)):
        top_object = read.value
        line = line_of(top_object.at, top_object.lines)
        params = {"problem": problem}
        mismatch = Finding(
            Code.SCHEMA_INVALID, top_object.file_node, params, file=top_object.file, line=line
        )
        return Outcome(None, (mismatch,))
    checked = (*read.findings, *check_tree(read.value))
    held = frozenset(f.node for f in checked if f.effect is Effect.NODE)
    return Outcome(read.value, (*checked, *check_subtree_bounds(read.value, held)))


def check_tree(tree: Built) -> tuple[Finding, ...]:
    """Every object's tree check, each problem placed where its object was written."""
    return tuple(_checked(tree, TreeContext(tree=tree)))


def _checked(built: Built, ctx: TreeContext) -> Iterator[Finding]:
    for wrapper in built.wrapped_by:  # a pass-through's own rules, such as a policy's
        yield from _checked(wrapper, ctx)
    part = built.placed.definition.kind.tree_check
    for problem in (*handles_once(built), *(() if part is None else part(built, ctx))):
        at = built.at / problem.at
        line = line_of(at, built.lines)
        yield Finding(problem.code, built.file_node, problem.params, at, built.file, line)
    for child in built.children:
        yield from _checked(child.built, ctx)
