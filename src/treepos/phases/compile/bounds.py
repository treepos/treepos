"""Every pass-through's bounds on what's below it, run once the tree is built.

Each object is checked against the chain of pass-throughs above it, outermost first: those around
its ancestors and those around it, each with how many nodes the object is below its child. A
pass-through is itself an object below those outside it. Each kind of pass-through checks every
object below its own, through its `bounds` part; then each its own subtree once, through its
`subtree_bounds`, knowing the nodes held already, those the first pass holds included. A problem
found twice is reported once.
"""

from collections.abc import Iterator
from typing import Any

from treepos.core.codes import Effect
from treepos.core.findings import Finding
from treepos.core.paths import NodePath
from treepos.framework.built import Built
from treepos.framework.kind import Kind
from treepos.framework.pass_through import Wrapping
from treepos.framework.problem import Problem
from treepos.phases.compile.lines import line_of

type Chain = tuple[tuple[Built, int], ...]  # each pass-through above, and its child's node depth


def check_bounds(tree: Built, held: frozenset[NodePath] = frozenset()) -> tuple[Finding, ...]:
    """Every pass-through's bounds; `held` are the nodes earlier findings hold."""
    objects = _once(_objects(tree, ()))
    held = held | {f.node for f in objects if f.effect is Effect.NODE}
    return _once((*objects, *_subtrees(tree, (), held)))


def _objects(built: Built, chain: Chain) -> Iterator[Finding]:
    here = chain
    for wrapper in built.wrapped_by:
        yield from _checked(wrapper, here)
        here = (*here, (wrapper, len(built.node.handles)))
    yield from _checked(built, here)
    for child in built.children:
        yield from _objects(child.built, here)


def _subtrees(built: Built, chain: Chain, held: frozenset[NodePath]) -> Iterator[Finding]:
    here = chain
    for wrapper in built.wrapped_by:
        kind = wrapper.placed.definition.kind
        if kind.subtree_bounds is not None:
            above = tuple(_own(here, wrapper, kind))
            for about, problem in kind.subtree_bounds(wrapper, built, above, held):
                yield _placed(about, problem)
        here = (*here, (wrapper, len(built.node.handles)))
    for child in built.children:
        yield from _subtrees(child.built, here, held)


def _checked(built: Built, chain: Chain) -> Iterator[Finding]:
    kinds = {w.placed.definition.kind.name: w.placed.definition.kind for w, _ in chain}
    for kind in kinds.values():
        if kind.bounds is not None:
            for about, problem in kind.bounds(tuple(_own(chain, built, kind)), built):
                yield _placed(about, problem)


def _own(chain: Chain, built: Built, kind: Kind[Any]) -> Iterator[Wrapping]:
    """The pass-throughs in `chain` of `kind`, each with `built`'s depth below its child."""
    for wrapper, depth in chain:
        if wrapper.placed.definition.kind is kind:
            yield Wrapping(wrapper, len(built.node.handles) - depth)


def _placed(about: Built, problem: Problem) -> Finding:
    at = about.at / problem.at
    line = line_of(at, about.lines)
    return Finding(problem.code, about.file_node, problem.params, at, about.file, line)


def _once(findings: Iterator[Finding] | tuple[Finding, ...]) -> tuple[Finding, ...]:
    seen: dict[tuple[object, ...], Finding] = {}
    for f in findings:
        seen.setdefault((f.code, f.node, f.at, tuple(f.params.items())), f)
    return tuple(seen.values())
