"""`treepos apply`: plan, apply to the live-state file, and the exit code each run earned."""

import json
from pathlib import Path
from typing import Any

import pytest
from tests.support.github_state import OWNER, live_state
from tests.support.plans import edited_plan, operation, statuses
from tests.support.runner_repo import RunnerRepo, acme, runner_repo
from tests.support.walk import written

from treepos.cli.main import main

TEAMS = [
    written("team", "devs", github={"name": "devs", "parent": "eng"}),
    written("team", "eng", github={"name": "eng", "privacy": "closed"}),
]
LIVE = live_state(acme={"teams": [{"name": "old", "privacy": "secret"}], "members": [OWNER]})


def repo(tmp_path: Path) -> RunnerRepo:
    """The runner repo declaring devs under eng, and GitHub holding only old, which it removes."""
    return runner_repo(tmp_path, org=acme(teams=TEAMS), live=LIVE)


def planned_repo(tmp_path: Path) -> RunnerRepo:
    made = repo(tmp_path)
    assert main(made.plan_arguments) == 0
    return made


def read(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def test_a_plan_applied_writes_each_operation_applied_and_the_result_complete(
    tmp_path: Path,
) -> None:
    made = planned_repo(tmp_path)
    assert main(made.apply_arguments) == 0
    applied = read(made.applied)
    assert applied["complete"] is True
    assert set(statuses(applied).values()) == {"applied"}


def test_a_plan_applied_again_is_refused_exiting_2_and_writing_nothing(tmp_path: Path) -> None:
    made = planned_repo(tmp_path)
    main(made.apply_arguments)
    made.applied.unlink()
    assert main(made.apply_arguments) == 2
    assert not made.applied.exists()


def test_apply_without_a_live_state_file_signs_in_with_the_runners_credential_so_exits_2_if_none(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    made = planned_repo(tmp_path)
    assert main(["apply", *made.plan_option], environ={}) == 2
    assert "--live-state" in capsys.readouterr().err  # it says how to apply to a file instead


def test_apply_refuses_a_raw_token_exiting_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    made = planned_repo(tmp_path)
    raw = ["--credential", "env:TREEPOS_TEST_TOKEN"]
    assert main(["apply", *made.plan_option, *raw], environ={}) == 2
    said = capsys.readouterr().err
    assert "never a raw token" in said
    assert "TREEPOS_TEST_TOKEN" not in said  # where the token is is never repeated


def test_a_write_github_refuses_exits_1_and_is_logged(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    made = planned_repo(tmp_path)
    edited_plan(  # devs is nested, so it can't be secret
        made.plan,
        lambda plan: operation(plan, "create", "team", "devs")["changes"].update(privacy="secret"),
    )
    capsys.readouterr()
    assert main(made.apply_arguments) == 1
    assert "apply_error" in capsys.readouterr().err
    assert read(made.applied)["complete"] is False


def test_apply_reads_the_plan_plan_writes_by_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    made = repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    assert main(["plan", *made.top_arguments, *made.live_option]) == 0
    assert main(["apply", *made.live_option]) == 0
    assert read(tmp_path / "treepos-apply.json")["complete"] is True


def test_a_plan_file_that_isnt_there_exits_2(tmp_path: Path) -> None:
    assert main(repo(tmp_path).apply_arguments) == 2


def test_an_operation_skipped_as_its_precondition_changed_exits_0(tmp_path: Path) -> None:
    made = planned_repo(tmp_path)
    changed = edited_plan(  # as if old changed since
        made.plan,
        lambda plan: operation(plan, "delete", "team", "old")["preconditions"].update(
            privacy="closed"
        ),
    )
    old = operation(changed, "delete", "team", "old")
    assert main(made.apply_arguments) == 0
    done = statuses(read(made.applied))
    assert (done.pop(old["id"]), set(done.values())) == ("skipped", {"applied"})


def test_with_no_verify_an_operation_is_written_as_planned_whatever_changed(
    tmp_path: Path,
) -> None:
    made = planned_repo(tmp_path)
    edited_plan(  # as if old changed since, which --no-verify doesn't look for
        made.plan,
        lambda plan: operation(plan, "delete", "team", "old")["preconditions"].update(
            privacy="closed"
        ),
    )
    assert main([*made.apply_arguments, "--no-verify"]) == 0
    assert set(statuses(read(made.applied)).values()) == {"applied"}


def test_a_result_that_cant_be_written_exits_2_after_logging(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    made = planned_repo(tmp_path)
    out = ["--out", str(tmp_path / "missing" / "applied.json")]
    assert main(["apply", *made.plan_option, *made.live_option, *out]) == 2
    assert "can't be written" in capsys.readouterr().err


def test_a_summary_that_cant_be_written_exits_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    made = planned_repo(tmp_path)
    summary = ["--summary", str(tmp_path / "missing" / "summary.md")]
    assert main([*made.apply_arguments, *summary]) == 2
    assert "summary can't be written" in capsys.readouterr().err
