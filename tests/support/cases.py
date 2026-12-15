"""What a test case compares of the files its run writes: what its run decides that it's about
(`scoped`), with what changes for no reason of its own masked (`masked`).

docs/contributing/testing.md says which, and why; `tests/test_cases.py` runs the cases."""

import hashlib
import json
import re
from dataclasses import dataclass
from importlib.metadata import version
from typing import cast

from treepos.catalogue import OBJECT_TYPES
from treepos.core.codes import Code, Severity
from treepos.pipeline.result.header import RESULT

DECIDED = ("ok", "counts", "findings", "applicable", "held", "operations")
STDERR = "stderr.txt"
ENGINE_VERSION = version("treepos")
ENGINE = re.compile(rb'("engine": \{\s*"version": ")([^"]*)(")')
FORMAT = re.compile(rb'(^  "result": ")([^"]*)(")', re.MULTILINE)
SNAPSHOT = re.compile(rb'("snapshot": ")([^"]*)(")')
_NOT_ERRORS = b"|".join(level.value.encode() for level in Severity if level is not Severity.ERROR)
FINDING_LINE = re.compile(b"^(" + _NOT_ERRORS + rb") (\S+) ")


def digest(live: bytes | None) -> bytes | None:
    """The snapshot a run takes of the live state `live`, if it read one."""
    return None if live is None else b"sha256:" + hashlib.sha256(live).hexdigest().encode()


def masked(data: bytes, live: bytes | None = None) -> bytes:
    """`data` with the engine's version as `[VERSION]`, the result format's version as `[RESULT]`
    and the snapshot as `[SNAPSHOT]`, each where it's this treepos's own, or, for the snapshot,
    that of `live`, the live state the case read."""
    for field, own, token in _masks(live):
        data = _swapped(data, field, own, token)
    return data


def _swapped(data: bytes, field: re.Pattern[bytes], old: bytes, new: bytes) -> bytes:
    """`data` with `field`'s value `old` written `new`, and any other value kept."""
    return field.sub(lambda m: m[1] + (new if m[2] == old else m[2]) + m[3], data)


def _masks(live: bytes | None) -> list[tuple[re.Pattern[bytes], bytes, bytes]]:
    """Each field masked: where to find it, the value that's masked, and what it's masked as."""
    masks = [
        (ENGINE, ENGINE_VERSION.encode(), b"[VERSION]"),
        (FORMAT, RESULT.encode(), b"[RESULT]"),
    ]
    read = digest(live)
    return masks if read is None else [*masks, (SNAPSHOT, read, b"[SNAPSHOT]")]


@dataclass(frozen=True)
class Scope:
    """What a case is about, short of all its output: the kinds of operation and the codes of
    finding it shows."""

    kinds: frozenset[str]
    codes: frozenset[str]

    def shows(self, level: str, code: str) -> bool:
        """Whether a case about this shows a finding: one of its codes, or any error."""
        return level == Severity.ERROR or code in self.codes


def scope(about: object) -> Scope | None:
    """The scope `about:` gives, or None for all of a case's output: `operations` is a list of
    kinds, or `all` of them, and `findings` a list of codes."""
    if about == "all":
        return None
    read = cast(dict[str, object], about) if isinstance(about, dict) else {}
    if not read or not set(read) <= {"operations", "findings"}:
        raise ValueError(f"about is all, or the operations and findings a case shows: {about!r}")
    operations, findings = read.get("operations", []), read.get("findings", [])
    if operations == "all":
        operations = list(OBJECT_TYPES)
    if not isinstance(operations, list) or not isinstance(findings, list):
        raise ValueError(f"about lists the operations and findings a case shows: {about!r}")
    kinds = frozenset(cast(list[str], operations))
    codes = frozenset(cast(list[str], findings))
    if not kinds | codes:
        raise ValueError(f"about lists something a case shows: {about!r}")
    if unknown := sorted(kinds - set(OBJECT_TYPES)) + sorted(codes - set(Code)):
        raise ValueError(f"about names no object type or code: {unknown}")
    return Scope(kinds, codes)


def scoped(path: str, data: bytes, about: Scope | None) -> bytes:
    """The written file at `path`, `data`, as a case about `about` compares it."""
    if about is None:
        return data
    if path == STDERR:
        return _scoped_stderr(data, about)
    if path.endswith(".json") and _is_plan(json.loads(data)):
        return _scoped_plan(data, about)
    return data


def _is_plan(result: object) -> bool:
    return isinstance(result, dict) and cast(dict[str, object], result).get("command") == "plan"


def _scoped_plan(data: bytes, about: Scope) -> bytes:
    """What a plan decided, with none of its header: only `about`'s operations, numbered among
    themselves, each needing only those of them it needed, and only the findings it shows,
    counted again."""
    plan = json.loads(data)
    findings = [f for f in plan["findings"] if about.shows(f["level"], f["code"])]
    kept = [op for op in plan["operations"] if op["target"]["kind"] in about.kinds]
    ids = {op["id"]: n for n, op in enumerate(kept, 1)}
    plan["findings"] = findings
    plan["counts"] = {level: sum(f["level"] == level for f in findings) for level in plan["counts"]}
    plan["operations"] = [
        {**op, "id": ids[op["id"]], "needs": [ids[n] for n in op["needs"] if n in ids]}
        for op in kept
    ]
    decided = {key: plan[key] for key in DECIDED}
    return (json.dumps(decided, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def _scoped_stderr(data: bytes, about: Scope) -> bytes:
    """Stderr with only the findings' lines `about` shows, and every line that isn't a
    warning's or an info's."""
    lines = data.splitlines(keepends=True)
    return b"".join(
        line
        for line in lines
        if (m := FINDING_LINE.match(line)) is None or about.shows(m[1].decode(), m[2].decode())
    )
