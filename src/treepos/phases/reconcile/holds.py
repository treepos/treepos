"""Holds: a node with an error that holds it plans nothing, nor does anything below it.

A finding holds its node at error level when its code's effect is `node`: its code's default
level, until the runner's `checks` can change it. Each held node is reported once, with the
codes that held it.
"""

from collections.abc import Iterable, Mapping

from treepos.core.codes import Code, Effect, Severity
from treepos.core.findings import Finding
from treepos.core.paths import NodePath


def held(findings: Iterable[Finding]) -> Mapping[NodePath, tuple[Code, ...]]:
    """Each node a finding holds, with the codes that hold it, in the order they were found."""
    holds: dict[NodePath, tuple[Code, ...]] = {}
    for finding in findings:
        info = finding.code.info
        if info.severity is Severity.ERROR and info.effect is Effect.NODE:
            codes = holds.get(finding.node, ())
            if finding.code not in codes:
                holds[finding.node] = (*codes, finding.code)
    return holds


def is_held(node: NodePath, holds: Mapping[NodePath, object]) -> bool:
    """Whether `node` is held, or is below one that is."""
    handles = {each.handles for each in holds}
    return any(node.handles[:depth] in handles for depth in range(len(node.handles) + 1))


def reported(holds: Mapping[NodePath, tuple[Code, ...]]) -> tuple[Finding, ...]:
    return tuple(
        Finding(Code.NODE_HELD, node, {"codes": ", ".join(codes)}) for node, codes in holds.items()
    )
