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
import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from tests.support.cases import STDERR, masked, scope, scoped
from tests.support.repo import RUN
from treepos.adapters.renderer_none.parse import parse
from treepos.catalogue import OBJECT_TYPES
from treepos.cli.main import main
from treepos.pipeline.memory_github import from_live_state, readers
from treepos.pipeline.services import Services
from treepos.pipeline.stamp import Stamp

CASES = Path(__file__).parent / "cases"
SHARED = CASES / "_shared"
ALL = sorted(path.parent for path in CASES.rglob("case.yaml"))
NOT_INPUTS = ("case.yaml", "expected")
STAMP = Stamp("00000000-0000-4000-8000-000000000001", "2026-11-28T00:00:00Z")
FIXED = Services(stamp=lambda: STAMP)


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
    read = readers(github, RUN)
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
