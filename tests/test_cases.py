"""The test cases in `tests/cases/`: each a command run from its folder, against golden files.

A case is a folder holding `case.yaml`, the command line after `treepos` (`run:`) and the exit
code it gives (`exit:`), with the files it reads beside it: the runner repo under `repos/` and a
live state in `github.yaml`. The runner file most cases read alike is in `_shared/`, copied in
first, so a case that writes its own keeps it. A case that runs after another, such as an apply
after the plan it applies, names it in `after:`, and starts from that case's files and what its
run writes. It runs in a copy of its folder over `_shared/`, so its command line is one anyone can
run there by hand. Each file the command writes or changes, and its stderr as `stderr.txt`, must
match the case's `expected/` byte for byte, and it deletes none; `pytest --update-golden` rewrites
them instead, for the diff to be reviewed.

A case says what it's about (`about:`): `all` of its output, or the kinds of operation and the
codes of finding it shows. Then the plan it writes is compared on what the run decided, never its
header: those operations, numbered among themselves, those findings and every error, counted
again, and whether it's ok and which nodes it holds. Its stderr is compared on the same findings'
lines and every line that isn't a warning's or an info's. So a change the case isn't about
rewrites none of its golden files, and an error, which changes what's planned, so fails the case
anyway, is kept for its golden files to say why.

A plan's ID and the time it was planned are fixed, so a case gives the same bytes every run; by
hand, each plan draws its own. The engine's version, the result format's version and the snapshot
of the live state the case read are masked, as docs/contributing/testing.md says.

Every plan case whose run writes a plan is held to an invariant too: the plan, applied to the live
state it was made from, leaves nothing to plan.
"""

import contextlib
import hashlib
import json
import re
import shutil
from dataclasses import dataclass
from importlib.metadata import version
from pathlib import Path
from typing import Any, cast

import pytest

from treepos.adapters.renderer_none.parse import parse
from treepos.catalogue import OBJECT_TYPES
from treepos.cli.main import main
from treepos.core.codes import Code
from treepos.github.repository.model import Placing
from treepos.pipeline.memory_github import from_live_state, readers
from treepos.pipeline.plan.stamp import Stamp
from treepos.pipeline.result.header import RESULT
from treepos.pipeline.services import Services

CASES = Path(__file__).parent / "cases"
SHARED = CASES / "_shared"
DECIDED = ("ok", "counts", "findings", "applicable", "held", "operations")
ALL = sorted(path.parent for path in CASES.rglob("case.yaml"))
NOT_INPUTS = ("case.yaml", "expected")
STDERR = "stderr.txt"
STAMP = Stamp("00000000-0000-4000-8000-000000000001", "2026-11-28T00:00:00Z")
FIXED = Services(stamp=lambda: STAMP)
ENGINE_VERSION = version("treepos")
ENGINE = re.compile(rb'("engine": \{\s*"version": ")([^"]*)(")')
FORMAT = re.compile(rb'(^  "result": ")([^"]*)(")', re.MULTILINE)
SNAPSHOT = re.compile(rb'("snapshot": ")([^"]*)(")')
FINDING_LINE = re.compile(rb"^(warning|info) (\S+) ")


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


def read_live_state(case: Path, folder: Path) -> bytes | None:
    """The live-state file `case`'s command reads, as it is in `folder`, if it reads one."""
    run = spec(case)["run"]
    if "--live-state" not in run:
        return None
    path = folder / run[run.index("--live-state") + 1]
    return path.read_bytes() if path.is_file() else None


def spec(case: Path) -> dict[str, Any]:
    read = parse((case / "case.yaml").read_text(encoding="utf-8"), file="case.yaml").value
    assert isinstance(read, dict), case
    return read


def inputs(case: Path, into: Path) -> None:
    """`case`'s files in `into`: its own, over those of the case it runs after and what that
    case's run writes, run there, or over the shared ones."""
    after = spec(case).get("after")
    if isinstance(after, str):
        inputs(CASES / after, into)
        with contextlib.chdir(into):
            assert main(spec(CASES / after)["run"], services=FIXED) == spec(CASES / after)["exit"]
    else:
        shutil.copytree(SHARED, into, dirs_exist_ok=True)
    shutil.copytree(case, into, ignore=shutil.ignore_patterns(*NOT_INPUTS), dirs_exist_ok=True)


@dataclass(frozen=True)
class Scope:
    """What a case is about, short of all its output: the kinds of operation and the codes of
    finding it shows."""

    kinds: frozenset[str]
    codes: frozenset[str]

    def shows(self, level: str, code: str) -> bool:
        """Whether a case about this shows a finding: one of its codes, or any error."""
        return level == "error" or code in self.codes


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


def test_the_engine_version_is_masked_where_it_is_the_installed_treepos() -> None:
    data = f'{{"engine": {{\n    "version": "{ENGINE_VERSION}"\n  }}}}'.encode()
    assert masked(data) == b'{"engine": {\n    "version": "[VERSION]"\n  }}'


def test_only_the_engine_field_is_masked() -> None:
    data = f'{{"engine": {{"version": "9.9.9"}}, "version": "{ENGINE_VERSION}"}}'.encode()
    assert masked(data) == data


def test_the_result_format_version_is_masked_where_it_is_this_treepos() -> None:
    data = f'{{\n  "result": "{RESULT}",\n  "command": "plan"\n}}'.encode()
    assert masked(data) == b'{\n  "result": "[RESULT]",\n  "command": "plan"\n}'


def test_any_other_result_format_version_is_kept_so_it_fails() -> None:
    data = b'{\n  "result": "9.9.9"\n}'
    assert masked(data) == data


def test_only_the_results_own_format_field_is_masked() -> None:
    data = f'{{"nested": {{\n    "result": "{RESULT}"\n  }}}}'.encode()
    assert masked(data) == data


def test_the_snapshot_is_masked_where_it_is_of_the_live_state_read() -> None:
    live = b"orgs: {}\n"
    data = b'{"snapshot": "' + (digest(live) or b"") + b'"}'
    assert masked(data, live) == b'{"snapshot": "[SNAPSHOT]"}'


def test_a_snapshot_of_any_other_live_state_is_kept_so_it_fails() -> None:
    data = b'{"snapshot": "sha256:' + b"0" * 64 + b'"}'
    assert masked(data, b"orgs: {}\n") == data


TEAMS = Scope(frozenset({"team"}), frozenset({"node_held"}))


def _plan(operations: list[dict[str, Any]], findings: list[dict[str, Any]]) -> bytes:
    counts = {"error": 0, "warning": 0, "info": 0}
    plan = {
        "command": "plan",
        "ok": True,
        "counts": counts,
        "findings": findings,
        "applicable": True,
        "held": [],
        "operations": operations,
    }
    return (json.dumps(plan, indent=2) + "\n").encode()


def _op(at: int, kind: str, needs: list[int]) -> dict[str, Any]:
    return {"id": at, "target": {"kind": kind}, "needs": needs}


def test_a_scoped_plan_keeps_its_kinds_operations_numbered_among_themselves() -> None:
    ops = [_op(1, "org_member", []), _op(2, "team", []), _op(3, "team", [1, 2])]
    kept = json.loads(scoped("treepos-plan.json", _plan(ops, []), TEAMS))["operations"]
    assert kept == [_op(1, "team", []), _op(2, "team", [1])]


def test_a_scoped_plan_keeps_what_the_run_decided_and_none_of_its_header() -> None:
    plan = json.loads(_plan([], []))
    plan |= {"engine": {"version": "9.9.9"}, "tree_id": "812044"}
    data = (json.dumps(plan, indent=2) + "\n").encode()
    assert list(json.loads(scoped("treepos-plan.json", data, TEAMS))) == list(DECIDED)


def test_a_scoped_plan_keeps_its_codes_findings_and_counts_them() -> None:
    held = {"code": "node_held", "level": "warning"}
    findings = [held, {"code": "repo_claimed", "level": "warning"}]
    plan = json.loads(scoped("treepos-plan.json", _plan([], findings), TEAMS))
    assert (plan["findings"], plan["counts"]) == ([held], {"error": 0, "warning": 1, "info": 0})


def test_a_scoped_plan_keeps_every_error_so_a_case_failing_on_one_says_why() -> None:
    error = {"code": "unknown_field", "level": "error"}
    plan = json.loads(scoped("treepos-plan.json", _plan([], [error]), TEAMS))
    assert (plan["findings"], plan["counts"]) == ([error], {"error": 1, "warning": 0, "info": 0})


def test_a_scoped_plan_keeps_each_held_node_with_every_code_that_holds_it() -> None:
    plan = json.loads(_plan([], []))
    plan["held"] = [{"node": "acme", "codes": ["unknown_field"]}]
    data = (json.dumps(plan, indent=2) + "\n").encode()
    assert json.loads(scoped("treepos-plan.json", data, TEAMS))["held"] == plan["held"]


def test_a_scoped_stderr_drops_an_info_it_is_not_about() -> None:
    assert scoped(STDERR, b"info repo_claimed acme: claimed\n", TEAMS) == b""


def test_a_scoped_stderr_keeps_every_error_line() -> None:
    err = b"error unknown_field acme: isn't a field\n"
    assert scoped(STDERR, err, TEAMS) == err


def test_a_scoped_stderr_keeps_its_codes_findings_and_every_line_that_isnt_one() -> None:
    err = (
        b"warning node_held acme: held\nwarning repo_claimed acme: claimed\ntreepos plan: stopped\n"
    )
    assert scoped(STDERR, err, TEAMS) == b"warning node_held acme: held\ntreepos plan: stopped\n"


def test_a_case_about_all_operations_keeps_every_kind() -> None:
    assert scope({"operations": "all"}) == Scope(frozenset(OBJECT_TYPES), frozenset())


def test_a_case_about_all_of_its_output_keeps_it_whole() -> None:
    plan = _plan([_op(1, "repository", [])], [{"code": "repo_claimed", "level": "warning"}])
    assert scoped("treepos-plan.json", plan, scope("all")) == plan


def test_a_scope_names_only_object_types_and_codes() -> None:
    with pytest.raises(ValueError, match=r"\['teams', 'repo_claim'\]"):
        scope({"operations": ["teams"], "findings": ["repo_claim"]})


@pytest.mark.parametrize(
    "about", [None, {}, {"operations": None}, {"operations": []}, {"kinds": ["team"]}]
)
def test_a_scope_is_all_or_lists_what_a_case_shows(about: object) -> None:
    with pytest.raises(ValueError, match="about"):
        scope(about)


def files(folder: Path) -> dict[str, bytes]:
    return {
        p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*") if p.is_file()
    }


def name(case: Path) -> str:
    return case.relative_to(CASES).as_posix()


@pytest.mark.parametrize("case", ALL, ids=name)
def test_a_case_gives_its_exit_code_and_writes_its_golden_files(
    case: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    update_golden: bool,
) -> None:
    inputs(case, tmp_path)
    capsys.readouterr()  # what the case it runs after printed
    about = scope(spec(case).get("about"))
    before, read = files(tmp_path), read_live_state(case, tmp_path)
    monkeypatch.chdir(tmp_path)
    code = main(spec(case)["run"], services=FIXED)
    after = files(tmp_path)
    changed = {p: data for p, data in after.items() if before.get(p) != data}
    changed[STDERR] = capsys.readouterr().err.encode("utf-8")
    written = {p: scoped(p, masked(data, read), about) for p, data in changed.items()}
    if update_golden:
        shutil.rmtree(case / "expected", ignore_errors=True)
        for path, data in written.items():
            (case / "expected" / path).parent.mkdir(parents=True, exist_ok=True)
            (case / "expected" / path).write_bytes(data)
    assert code == spec(case)["exit"]
    assert set(before) <= set(after), "a command deletes none of the files it's given"
    assert written == files(case / "expected")


SETTLED = CASES / "orgs" / "settled-plans-nothing"


def test_the_settled_case_holds_something_of_every_object_type() -> None:
    github = from_live_state(SETTLED / "github.yaml").github
    read = readers(github, Placing(tree="812044", org_node="812044"))
    assert set(read) == set(OBJECT_TYPES)
    assert [name for name, reader in read.items() if not reader.read("acme")] == []


PLANS = [case for case in ALL if spec(case)["run"][0] == "plan" and spec(case)["exit"] != 2]


@pytest.mark.parametrize("case", PLANS, ids=name)
def test_a_plan_applied_to_its_live_state_leaves_nothing_to_plan(
    case: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    inputs(case, tmp_path)
    monkeypatch.chdir(tmp_path)
    run = [*spec(case)["run"], "--out", "plan.json"]
    assert main(run, services=FIXED) == spec(case)["exit"]
    runner_and_live = [arg for pair in _options(run, "--runner", "--live-state") for arg in pair]
    applying = ["apply", "--plan", "plan.json", *runner_and_live, "--out", "applied.json"]
    assert main(applying, services=FIXED) == 0
    Path("plan.json").unlink()
    assert main(run, services=FIXED) == spec(case)["exit"]
    assert json.loads(Path("plan.json").read_text(encoding="utf-8"))["operations"] == []


def _options(run: list[str], *names: str) -> list[tuple[str, str]]:
    return [(arg, run[i + 1]) for i, arg in enumerate(run) if arg in names]
