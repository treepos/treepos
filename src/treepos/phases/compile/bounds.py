"""Every pass-through's bounds on what's below it, run once the tree is built.

Each object is checked against the chain of pass-throughs above it, outermost first: those around
its ancestors and those around it, each with how many nodes the object is below its child. A
pass-through is itself an object below those outside it. Each kind of pass-through checks the ones
of its own kind, through its `bounds` part; a problem it finds twice is reported once.
"""

from collections.abc import Iterator, Sequence

from treepos.core.findings import Finding
from treepos.framework.built import Built
from treepos.framework.pass_through import Wrapping
from treepos.phases.compile.lines import line_of

type Chain = tuple[
    tuple[Built, int], ...
]  # each pass-through above, and the node depth of its child


def check_bounds(tree: Built) -> tuple[Finding, ...]:
    seen: dict[tuple[object, ...], Finding] = {}
    for finding in _walk(tree, ()):
        seen.setdefault(
            (finding.code, finding.node, finding.at, tuple(finding.params.items())), finding
        )
    return tuple(seen.values())


def _walk(built: Built, chain: Chain) -> Iterator[Finding]:
    here = chain
    for wrapper in built.wrapped_by:
        yield from _checked(wrapper, here)
        here = (*here, (wrapper, len(built.node.handles)))
    yield from _checked(built, here)
    for child in built.children:
        yield from _walk(child.built, here)


def _checked(built: Built, chain: Chain) -> Iterator[Finding]:
    kinds = {w.placed.definition.kind.name: w.placed.definition.kind for w, _ in chain}
    for kind in kinds.values():
        if kind.bounds is None:
            continue
        own = [
            Wrapping(w, len(built.node.handles) - depth)
            for w, depth in chain
            if w.placed.definition.kind is kind
        ]
        for about, problem in kind.bounds(_sequence(own), built):
            at = about.at / problem.at
            line = line_of(at, about.lines)
            yield Finding(problem.code, about.file_node, problem.params, at, about.file, line)


def _sequence(wrappings: list[Wrapping]) -> Sequence[Wrapping]:
    return tuple(wrappings)
