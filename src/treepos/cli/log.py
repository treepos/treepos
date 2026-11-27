"""The text log: one line per finding on stderr, with its level, code and node, and where."""

import sys
from collections.abc import Iterable

from treepos.core.findings import Finding
from treepos.pipeline.result.header import ordered


def log(findings: Iterable[Finding]) -> None:
    """Each finding on stderr, in the order the result lists them."""
    for finding in ordered(findings):
        print(line(finding), file=sys.stderr)


def line(finding: Finding) -> str:
    """`error unknown_field acme: isn't a field of team 0.1 (repo@rev:path:9, spec.colour)`."""
    where: list[str] = []
    if finding.file is not None:
        where.append(str(finding.file) + ("" if finding.line is None else f":{finding.line}"))
    if finding.at is not None:
        where.append(str(finding.at))
    place = f" ({', '.join(where)})" if where else ""
    level, node = finding.code.info.severity.value, str(finding.node) or "(root)"
    return f"{level} {finding.code.value} {node}: {finding.summary}{place}"
