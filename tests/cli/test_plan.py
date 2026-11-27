"""`treepos plan`: the result to `--out`, the log to stderr, and the exit code the run earned."""

import json
from pathlib import Path
from typing import Any

import pytest

from treepos.cli.main import main

RUNNER = """kind: runner
version: 0.1.0
handle: acme-runner
spec:
  top: {kind: ref/file, version: 0.1.0, handle: acme, spec: {file: org.yaml}}
"""

ORG = """kind: organization
version: 0.1.0
handle: acme
spec:
  github: {login: acme, owners: [will]}
  break_glass: [will]
  teams:
    - {kind: team, version: 0.1.0, handle: devs, spec: {github: {name: devs}}}
"""


def repo(tmp_path: Path, *, runner: str = RUNNER, org: str = ORG) -> list[str]:
    """The runner repo and a live state written under `tmp_path`, as the arguments to plan them."""
    treepos = tmp_path / "acme-runner" / ".treepos"
    treepos.mkdir(parents=True)
    (treepos / "runner.yaml").write_text(runner, encoding="utf-8")
    (treepos / "org.yaml").write_text(org, encoding="utf-8")
    (tmp_path / "github.yaml").write_text("orgs: {acme: {}}\n", encoding="utf-8")
    return [
        "plan",
        "--runner",
        str(treepos / "runner.yaml"),
        "--live-state",
        str(tmp_path / "github.yaml"),
        "--out",
        str(tmp_path / "plan.json"),
    ]


def written(tmp_path: Path) -> Any:
    return json.loads((tmp_path / "plan.json").read_text(encoding="utf-8"))


def test_a_clean_plan_is_written_to_out_and_exits_0(tmp_path: Path) -> None:
    assert main(repo(tmp_path)) == 0
    result = written(tmp_path)
    assert (result["command"], result["ok"]) == ("plan", True)
    assert [op["op"] for op in result["operations"]] == ["create"]


def test_out_dash_writes_the_result_to_stdout(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    arguments = repo(tmp_path)
    arguments[-1] = "-"
    assert main(arguments) == 0
    assert json.loads(capsys.readouterr().out)["command"] == "plan"


def test_error_findings_are_logged_written_and_exit_1(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    broken = ORG.replace("{github: {name: devs}}", "{github: {name: devs}, colour: red}")
    assert main(repo(tmp_path, org=broken)) == 1
    log = capsys.readouterr().err
    assert "error unknown_field acme: isn't a field of team 0.1" in log
    assert "acme-runner@local:.treepos/org.yaml:" in log
    assert written(tmp_path)["ok"] is False


def test_an_error_that_stops_the_run_exits_2_and_is_still_written(tmp_path: Path) -> None:
    assert main(repo(tmp_path, runner=ORG)) == 2
    assert written(tmp_path)["applicable"] is False


def test_a_run_that_cant_start_exits_2_saying_why_and_writes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    arguments = repo(tmp_path)
    (tmp_path / "github.yaml").write_text("orgs: [", encoding="utf-8")
    assert main(arguments) == 2
    assert "github.yaml" in capsys.readouterr().err
    assert not (tmp_path / "plan.json").exists()


def test_without_a_live_state_file_plan_exits_2_as_live_github_isnt_read_yet(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    arguments = repo(tmp_path)
    del arguments[3:5]
    assert main(arguments) == 2
    assert "--live-state" in capsys.readouterr().err


def test_a_result_that_cant_be_written_exits_2_after_logging_the_findings(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    arguments = repo(
        tmp_path, org=ORG.replace("{github: {name: devs}}", "{github: {name: devs}, colour: red}")
    )
    arguments[-1] = str(tmp_path / "missing" / "plan.json")
    assert main(arguments) == 2
    log = capsys.readouterr().err
    assert "unknown_field" in log
    assert "can't be written" in log
