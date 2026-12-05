"""A plan result's operations as a test asserts them: by what each is, its op and the kind and name
it targets, never by where it is in the plan, so a test checks the operations it's about and holds
when the plan gains others."""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any


def planned(result: Any) -> list[tuple[str, str]]:
    """Each operation of the plan `result`, as JSON, by its op and its target's kind, in order."""
    return [(op["op"], op["target"]["kind"]) for op in result["operations"]]


def operation(result: Any, op: str, kind: str, name: str) -> Any:
    """The one operation of the plan `result` that's `op` on the `kind` named `name`, by its
    target's name or slug, to read or change."""
    found = [
        each
        for each in result["operations"]
        if (each["op"], each["target"]["kind"]) == (op, kind)
        and name in (each["target"].get("name"), each["target"].get("slug"))
    ]
    assert len(found) == 1, f"the plan holds {len(found)} {op} of {kind} {name}"
    return found[0]


def statuses(applied: Any) -> dict[Any, str]:
    """Each operation's status in the apply `result`, by the operation's ID."""
    return {each["id"]: each["status"] for each in applied["operations"]}


def edited_plan(path: Path, change: Callable[[Any], object]) -> Any:
    """The plan written at `path`, as `change` edits it, written back and returned: to make it as
    it would be had something been different since it was made."""
    result = json.loads(path.read_text(encoding="utf-8"))
    change(result)
    path.write_text(json.dumps(result), encoding="utf-8")
    return result
