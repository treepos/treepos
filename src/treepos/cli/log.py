"""The text log: one line per finding on stderr, with its level, code and node, and where; and,
for a finding a command-line option answers, which. A finding's own words name no option, as the
plan file and the result carry them to readers that aren't this command line."""

import sys
from collections.abc import Iterable

from treepos.cli.options import RUNNER_REPO_ID
from treepos.core.codes import Code
from treepos.core.findings import Finding
from treepos.pipeline.result.header import ordered

# The option that answers each finding it does, as this command line names it.
ANSWERED_BY = {Code.RUNNER_REPO_UNNAMED: f"name one with {RUNNER_REPO_ID}"}


def log(findings: Iterable[Finding]) -> None:
    """Each finding on stderr, in the order the result lists them."""
    for finding in ordered(findings):
        print(line(finding), file=sys.stderr)


def line(finding: Finding) -> str:
    """`error unknown_field acme: isn't a field of team (repo@rev:path:9, spec.colour)`."""
    where: list[str] = []
    if finding.file is not None:
        where.append(str(finding.file) + ("" if finding.line is None else f":{finding.line}"))
    if finding.at is not None:
        where.append(str(finding.at))
    place = f" ({', '.join(where)})" if where else ""
    level, node = finding.code.info.severity.value, str(finding.node) or "(root)"
    answer = f": {ANSWERED_BY[finding.code]}" if finding.code in ANSWERED_BY else ""
    return f"{level} {finding.code.value} {node}: {finding.summary}{answer}{place}"
