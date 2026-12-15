"""Keeping the workflow templates' action pins in line with the repo's workflows
(scripts/template_pins.py)."""

from __future__ import annotations

from pathlib import Path

import pytest

import template_pins as t

OLD = "a" * 40
NEW = "b" * 40
OTHER = "c" * 40


def use(action: str, sha: str, version: str) -> str:
    return f"      - uses: {action}@{sha} # {version}\n"


def repo(tmp_path: Path, *, workflows: list[str], template: str) -> Path:
    """A repo of workflow files, each one's text, and one template."""
    folder = tmp_path / t.WORKFLOWS
    folder.mkdir(parents=True)
    for number, text in enumerate(workflows):
        (folder / f"w{number}.yml").write_text(text, encoding="utf-8")
    (tmp_path / t.TEMPLATES).mkdir(parents=True)
    (tmp_path / t.TEMPLATES / "pointer.yml").write_text(template, encoding="utf-8")
    return tmp_path


def template_of(root: Path) -> str:
    return (root / t.TEMPLATES / "pointer.yml").read_text(encoding="utf-8")


def test_sync_sets_a_stale_pin_and_its_version_comment(tmp_path: Path) -> None:
    root = repo(
        tmp_path,
        workflows=[use("actions/checkout", NEW, "v7.0.2")],
        template="name: x\n" + use("actions/checkout", OLD, "v7.0.1"),
    )
    assert t.main(["sync"], root) == 0
    assert template_of(root) == "name: x\n" + use("actions/checkout", NEW, "v7.0.2")


def test_sync_says_what_it_changed(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = repo(
        tmp_path,
        workflows=[use("actions/checkout", NEW, "v7.0.2")],
        template=use("actions/checkout", OLD, "v7.0.1"),
    )
    t.main(["sync"], root)
    assert f"{OLD} # v7.0.1 -> {NEW} # v7.0.2" in capsys.readouterr().out


def test_sync_leaves_an_action_the_workflows_dont_use(tmp_path: Path) -> None:
    template = use("actions/cache", OLD, "v4.0.0")
    root = repo(tmp_path, workflows=[use("actions/checkout", NEW, "v7.0.2")], template=template)
    assert t.main(["sync"], root) == 0
    assert template_of(root) == template


def test_sync_leaves_a_local_reusable_workflow_call_beside_a_stale_pin(tmp_path: Path) -> None:
    local = "    uses: ./.github/workflows/x.yml # a comment\n"
    root = repo(
        tmp_path,
        workflows=[use("actions/checkout", NEW, "v7.0.2")],
        template=local + use("actions/checkout", OLD, "v7.0.1"),
    )
    t.main(["sync"], root)
    assert template_of(root) == local + use("actions/checkout", NEW, "v7.0.2")


def test_sync_takes_an_action_in_a_subfolder_by_its_whole_name(tmp_path: Path) -> None:
    root = repo(
        tmp_path,
        workflows=[use("github/codeql-action/analyze", NEW, "v4.1.0")],
        template=use("github/codeql-action/analyze", OLD, "v4.0.0"),
    )
    t.main(["sync"], root)
    assert template_of(root) == use("github/codeql-action/analyze", NEW, "v4.1.0")


def test_check_passes_when_the_templates_pin_as_the_workflows_do(tmp_path: Path) -> None:
    pinned = use("actions/checkout", NEW, "v7.0.2")
    root = repo(tmp_path, workflows=[pinned, pinned], template=pinned)
    assert t.main(["check"], root) == 0


def test_check_passes_for_an_action_the_workflows_dont_use(tmp_path: Path) -> None:
    root = repo(
        tmp_path,
        workflows=[use("actions/checkout", NEW, "v7.0.2")],
        template=use("actions/cache", OLD, "v4.0.0"),
    )
    assert t.main(["check"], root) == 0


def test_check_fails_naming_the_template_the_action_and_both_pins(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(
        tmp_path,
        workflows=[use("actions/checkout", NEW, "v7.0.2")],
        template=use("actions/checkout", OLD, "v7.0.1"),
    )
    assert t.main(["check"], root) == 1
    problem = capsys.readouterr().err
    for name in ["pointer.yml", "actions/checkout", f"{OLD} # v7.0.1", f"{NEW} # v7.0.2"]:
        assert name in problem


def test_check_changes_no_file(tmp_path: Path) -> None:
    template = use("actions/checkout", OLD, "v7.0.1")
    root = repo(tmp_path, workflows=[use("actions/checkout", NEW, "v7.0.2")], template=template)
    t.main(["check"], root)
    assert template_of(root) == template


def test_workflows_that_pin_an_action_two_ways_fail_check(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(
        tmp_path,
        workflows=[
            use("actions/checkout", NEW, "v7.0.2"),
            use("actions/checkout", OTHER, "v7.0.3"),
        ],
        template=use("actions/checkout", NEW, "v7.0.2"),
    )
    assert t.main(["check"], root) == 1
    assert "actions/checkout is pinned as" in capsys.readouterr().err


def test_workflows_that_pin_an_action_two_ways_make_sync_refuse(tmp_path: Path) -> None:
    template = use("actions/checkout", OLD, "v7.0.1")
    root = repo(
        tmp_path,
        workflows=[
            use("actions/checkout", NEW, "v7.0.2"),
            use("actions/checkout", OTHER, "v7.0.3"),
        ],
        template=template,
    )
    assert t.main(["sync"], root) == 1
    assert template_of(root) == template


def test_an_unknown_command_is_refused() -> None:
    assert t.main(["sing"]) == 2
