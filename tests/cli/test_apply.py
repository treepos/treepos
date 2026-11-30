"""`treepos apply`: plan, apply to the live-state file, and plan again to nothing."""

import json
from pathlib import Path
from typing import Any

import pytest

from treepos.cli.main import main

RUNNER = """kind: runner
version: 0.1.0
handle: acme-runner
spec:
  tree: "812044"
  top: {kind: ref/file, version: 0.1.0, handle: acme, spec: {file: org.yaml}}
"""

ORG = """kind: organization
version: 0.1.0
handle: acme
spec:
  github: {login: acme, owners: [will], members: [will]}
  break_glass: [will]
  people:
    kind: people
    version: 0.1.0
    handle: acme-people
    spec:
      accounts:
        - {kind: account, version: 0.1.0, handle: will, spec: {host: github.com, id: 1}}
  teams:
    - {kind: team, version: 0.1.0, handle: devs, spec: {github: {name: devs, parent: eng}}}
    - {kind: team, version: 0.1.0, handle: eng, spec: {github: {name: eng}}}
"""


def repo(tmp_path: Path) -> dict[str, Path]:
    treepos = tmp_path / "acme-runner" / ".treepos"
    treepos.mkdir(parents=True)
    (treepos / "runner.yaml").write_text(RUNNER, encoding="utf-8")
    (treepos / "org.yaml").write_text(ORG, encoding="utf-8")
    (tmp_path / "github.yaml").write_text(
        "orgs:\n  acme:\n    teams:\n      - {name: old, privacy: secret}\n"
        "    members:\n      - {id: 1, role: owner}\n",
        encoding="utf-8",
    )
    return {
        "runner": treepos / "runner.yaml",
        "live": tmp_path / "github.yaml",
        "plan": tmp_path / "plan.json",
        "applied": tmp_path / "applied.json",
    }


def plan(paths: dict[str, Path]) -> int:
    return main(
        ["plan", "--runner", str(paths["runner"]), "--live-state", str(paths["live"]),
         "--out", str(paths["plan"])]
    )  # fmt: skip


def apply(paths: dict[str, Path]) -> int:
    return main(
        ["apply", "--plan", str(paths["plan"]), "--runner", str(paths["runner"]),
         "--live-state", str(paths["live"]), "--out", str(paths["applied"])]
    )  # fmt: skip


def read(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def test_a_plan_applied_leaves_nothing_to_plan(tmp_path: Path) -> None:
    paths = repo(tmp_path)
    assert plan(paths) == 0
    assert [op["op"] for op in read(paths["plan"])["operations"]] == [
        "define",
        "create",
        "create",
        "delete",
    ]
    assert apply(paths) == 0
    applied = read(paths["applied"])
    assert applied["complete"] is True
    assert [op["status"] for op in applied["operations"]] == ["applied"] * 4
    assert plan(paths) == 0
    assert read(paths["plan"])["operations"] == []


def test_a_plan_applied_again_is_refused_exiting_2_and_writing_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    paths = repo(tmp_path)
    plan(paths)
    apply(paths)
    paths["applied"].unlink()
    assert apply(paths) == 2
    assert "another live state" in capsys.readouterr().err
    assert not paths["applied"].exists()


def test_a_tree_read_through_refs_from_the_runners_folder_isnt_refused_as_a_preview(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    paths = repo(tmp_path)
    plan(paths)
    assert main(["apply", "--plan", str(paths["plan"]), "--runner", str(paths["runner"])]) == 2
    assert "credential, which it doesn't declare" in capsys.readouterr().err  # not as a preview


def test_a_write_github_refuses_exits_1_and_is_logged(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    paths = repo(tmp_path)
    plan(paths)
    result = read(paths["plan"])
    result["operations"][2]["changes"]["privacy"] = "secret"  # devs is nested, so can't be secret
    paths["plan"].write_text(json.dumps(result), encoding="utf-8")
    capsys.readouterr()
    assert apply(paths) == 1
    assert "apply_error" in capsys.readouterr().err
    assert read(paths["applied"])["complete"] is False


def test_apply_reads_the_plan_plan_writes_by_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    paths = repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    live, runner = str(paths["live"]), str(paths["runner"])
    assert main(["plan", "--runner", runner, "--live-state", live]) == 0
    assert main(["apply", "--runner", runner, "--live-state", live]) == 0
    assert read(tmp_path / "treepos-apply.json")["complete"] is True


def test_a_plan_file_that_isnt_there_exits_2(tmp_path: Path) -> None:
    paths = repo(tmp_path)
    assert apply(paths) == 2


def test_an_operation_skipped_as_its_precondition_changed_exits_0(tmp_path: Path) -> None:
    paths = repo(tmp_path)
    plan(paths)
    result = read(paths["plan"])
    result["operations"][3]["preconditions"]["privacy"] = "closed"  # as if old changed since
    paths["plan"].write_text(json.dumps(result), encoding="utf-8")
    assert apply(paths) == 0
    assert [op["status"] for op in read(paths["applied"])["operations"]] == [
        "applied",
        "applied",
        "applied",
        "skipped",
    ]


def test_a_result_that_cant_be_written_exits_2_after_logging(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    paths = repo(tmp_path)
    plan(paths)
    paths["applied"] = tmp_path / "missing" / "applied.json"
    assert apply(paths) == 2
    assert "can't be written" in capsys.readouterr().err


def test_the_workflow_is_told_whether_every_operation_was_applied(tmp_path: Path) -> None:
    paths = repo(tmp_path)
    plan(paths)
    outputs = tmp_path / "github-output"
    arguments = ["apply", "--plan", str(paths["plan"]), "--runner", str(paths["runner"])]
    arguments += ["--live-state", str(paths["live"]), "--out", str(paths["applied"])]
    assert main([*arguments, "--github-output", str(outputs)]) == 0
    assert outputs.read_text(encoding="utf-8") == "complete=true\n"


def test_the_result_names_the_ref_of_the_action_that_ran_it_or_none(tmp_path: Path) -> None:
    paths = repo(tmp_path)
    plan(paths)
    arguments = ["apply", "--plan", str(paths["plan"]), "--runner", str(paths["runner"])]
    arguments += ["--live-state", str(paths["live"]), "--out", str(paths["applied"])]
    assert main([*arguments, "--engine-ref", ""]) == 0  # as GitHub may give an action's ref
    assert read(paths["applied"])["engine"]["ref"] is None
