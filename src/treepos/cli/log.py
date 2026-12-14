"""The text log: one line per finding of a command's result on stderr, with its level, code and
node, and where; and, for a finding a command-line option answers, which. It's rendered from the
result, as the summary is, so both say what the result says. A finding's own words name no option,
as the plan file and the result carry them to readers that aren't this command line."""

import sys
from typing import Any

from treepos.cli.options import RUNNER_REPO_ID
from treepos.core.codes import Code

# The option that answers each finding it does, as this command line names it.
ANSWERED_BY = {Code.RUNNER_REPO_UNNAMED.value: f"name one with {RUNNER_REPO_ID}"}


def log(result: dict[str, Any]) -> None:
    """Each of a result's findings on stderr, in the order it lists them."""
    for finding in result["findings"]:
        print(line(finding), file=sys.stderr)


def line(finding: dict[str, Any]) -> str:
    """`error unknown_field acme: isn't a field of team (repo@rev:path:9, spec.colour)`, from a
    finding as the result writes it."""
    where: list[str] = []
    if (location := finding["location"]) is not None:
        at = f"{location['repo']}@{location['revision']}:{location['file']}"
        where.append(at + ("" if location["line"] is None else f":{location['line']}"))
    if (path := finding["params"].get("path")) is not None:
        where.append(str(path))
    place = f" ({', '.join(where)})" if where else ""
    code, node = finding["code"], finding["node"] or "(root)"
    answer = f": {ANSWERED_BY[code]}" if code in ANSWERED_BY else ""
    return f"{finding['level']} {code} {node}: {finding['summary']}{answer}{place}"
