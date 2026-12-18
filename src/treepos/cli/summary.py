"""A command's result as a Markdown summary, which the command adds to the file `--summary` names,
as Actions reads a job's summary. Nothing reads `$GITHUB_STEP_SUMMARY` on its own: the flag names
the file.

It's rendered from the result, so it says nothing the result doesn't: the counts of findings, the
operations as a table, and each finding as the log writes it. Apply's result names an operation
only by its ID, so its summary describes each from the plan it applied. Every value is escaped,
since a name in a file or GitHub's own words may hold anything.
"""

import json
import re
from collections.abc import Sequence
from typing import Any

from treepos.cli.log import line

_PUNCTUATION = re.compile(r"([!-/:-@\[-`{-~])")  # every ASCII punctuation mark, as Markdown escapes


def plan_summary(result: dict[str, Any]) -> str:
    rows = [
        [str(op["id"]), *_described(op), ", ".join(op["changes"])] for op in result["operations"]
    ]
    return _summary(
        "plan", result, _planned(result), _table(["#", "Operation", "Target", "Changes"], rows)
    )


def apply_summary(result: dict[str, Any], planned: Sequence[Any]) -> str:
    """`planned` is the plan's operations, which the result's are, by ID, in order."""
    rows = [
        [str(step["id"]), *_described(op), _status(step)]
        for op, step in zip(planned, result["operations"], strict=True)
    ]
    return _summary(
        "apply",
        result,
        f"Plan {escape(result['plan_id'])}.",
        _table(["#", "Operation", "Target", "Status"], rows),
    )


def escape(text: str) -> str:
    """`text` as Markdown shows it, on one line: each run of whitespace one space, and every
    punctuation mark escaped, so nothing in it is a link, an image, HTML or a table's edge."""
    return _PUNCTUATION.sub(r"\\\1", " ".join(text.split()))


def _summary(command: str, result: dict[str, Any], said: str, table: str) -> str:
    counts = result["counts"]
    count = f"Errors: {counts['error']}, warnings: {counts['warning']}, info: {counts['info']}."
    findings = [f"- {escape(line(finding))}" for finding in result["findings"]]
    blocks = [f"### treepos {command}", f"{count} {said}", table, "\n".join(findings)]
    return "\n\n".join(block for block in blocks if block) + "\n"


def _planned(result: dict[str, Any]) -> str:
    if result["org"] is None:
        return "No plan could be made."
    org = escape(result["org"])
    if not result["applicable"]:
        reasons = escape(", ".join(result["preview"]))
        return f"A preview of {org}, which can't be applied: {reasons}."
    if not result["operations"]:
        return f"No changes to {org}."
    return f"Operations to apply to {org}: {len(result['operations'])}."


def _described(op: dict[str, Any]) -> list[str]:
    """An operation's name and its target: the target's kind, then its other fields but the org,
    the summary's own."""
    target = op["target"]
    fields = (
        f"{name}={json.dumps(value, ensure_ascii=False)}"
        for name, value in target.items()
        if name not in ("kind", "org")
    )
    return [op["op"], " ".join([target["kind"], *fields])]


def _status(step: dict[str, Any]) -> str:
    return step["status"] if step["reason"] is None else f"{step['status']}: {step['reason']}"


def _table(headers: list[str], rows: list[list[str]]) -> str:
    """A Markdown table of `rows`, each cell escaped; nothing for no rows."""
    if not rows:
        return ""
    lines = [headers, ["---"] * len(headers), *([escape(cell) for cell in row] for row in rows)]
    return "\n".join(f"| {' | '.join(cells)} |" for cells in lines)
