"""The test cases in `tests/cases/`: each a command run from its folder, against golden files.

A case is a folder holding `case.yaml`, the command line after `treepos` (`run:`) and the exit
code it gives (`exit:`), with the files it reads beside it: the runner repo under `repos/` and a
live state in `github.yaml`. A case that runs after another, such as an apply after the plan it
applies, names it in `after:`, and starts from that case's files and what it wrote. It runs in a
copy of its folder, so its command line is one anyone can run there by hand. Each file the command
writes or changes, and its stderr as `stderr.txt`, must match the case's `expected/` byte for
byte, and it deletes none; `pytest --update-golden` rewrites them instead, for the diff to be
reviewed.

A plan's ID and the time it was planned are fixed, so a case gives the same bytes every run; by
hand, each plan draws its own. The engine's version is masked, as docs/contributing/testing.md
says.

Every plan case whose run writes a plan is held to an invariant too: the plan, applied to the live
state it was made from, leaves nothing to plan.
"""

import json
import re
import shutil
from importlib.metadata import version
from pathlib import Path
from typing import Any

import pytest

from treepos.adapters.renderer_none.parse import parse
from treepos.cli.main import main
from treepos.pipeline.plan.stamp import Stamp
from treepos.pipeline.services import Services

CASES = Path(__file__).parent / "cases"
ALL = sorted(path.parent for path in CASES.rglob("case.yaml"))
NOT_INPUTS = ("case.yaml", "expected")
STDERR = "stderr.txt"
STAMP = Stamp("00000000-0000-4000-8000-000000000001", "2026-11-28T00:00:00Z")
FIXED = Services(stamp=lambda: STAMP)
ENGINE_VERSION = version("treepos")
ENGINE = re.compile(rb'("engine": \{\s*"version": ")([^"]*)(")')


def masked(data: bytes) -> bytes:
    """`data` with the engine's version as `[VERSION]`, where it's this treepos's own."""
    own = ENGINE_VERSION.encode()
    return ENGINE.sub(lambda m: m[1] + (b"[VERSION]" if m[2] == own else m[2]) + m[3], data)


def unmasked(data: bytes) -> bytes:
    """`data` with a masked engine version given back, for a case that reads it."""
    own = ENGINE_VERSION.encode()
    return ENGINE.sub(lambda m: m[1] + (own if m[2] == b"[VERSION]" else m[2]) + m[3], data)


def spec(case: Path) -> dict[str, Any]:
    read = parse((case / "case.yaml").read_text(encoding="utf-8"), file="case.yaml").value
    assert isinstance(read, dict), case
    return read


def inputs(case: Path, into: Path) -> None:
    """`case`'s files in `into`: its own, over those and the output of the case it runs after."""
    after = spec(case).get("after")
    if isinstance(after, str):
        inputs(CASES / after, into)
        written = {p: d for p, d in files(CASES / after / "expected").items() if p != STDERR}
        for path, data in written.items():
            (into / path).parent.mkdir(parents=True, exist_ok=True)
            (into / path).write_bytes(unmasked(data))
    shutil.copytree(case, into, ignore=shutil.ignore_patterns(*NOT_INPUTS), dirs_exist_ok=True)


def test_the_engine_version_is_masked_where_it_is_the_installed_treepos() -> None:
    data = f'{{"engine": {{\n    "version": "{ENGINE_VERSION}"\n  }}}}'.encode()
    assert masked(data) == b'{"engine": {\n    "version": "[VERSION]"\n  }}'


def test_only_the_engine_field_is_masked() -> None:
    data = f'{{"engine": {{"version": "9.9.9"}}, "version": "{ENGINE_VERSION}"}}'.encode()
    assert masked(data) == data


def test_a_masked_version_is_unmasked_for_a_case_that_reads_it() -> None:
    data = f'{{"engine": {{"version": "{ENGINE_VERSION}"}}}}'.encode()
    assert unmasked(masked(data)) == data


def test_unmasking_keeps_any_other_engine_version() -> None:
    data = b'{"engine": {"version": "9.9.9"}}'
    assert unmasked(data) == data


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
    before = files(tmp_path)
    monkeypatch.chdir(tmp_path)
    code = main(spec(case)["run"], services=FIXED)
    after = files(tmp_path)
    written = {path: masked(data) for path, data in after.items() if before.get(path) != data}
    written[STDERR] = capsys.readouterr().err.encode("utf-8")
    if update_golden:
        shutil.rmtree(case / "expected", ignore_errors=True)
        for path, data in written.items():
            (case / "expected" / path).parent.mkdir(parents=True, exist_ok=True)
            (case / "expected" / path).write_bytes(data)
    assert code == spec(case)["exit"]
    assert set(before) <= set(after), "a command deletes none of the files it's given"
    assert written == files(case / "expected")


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
