"""The runner repo a test writes to disk: its files, and the options that name them."""

import json
from pathlib import Path

from tests.support.github_state import live_state
from tests.support.org import organization
from tests.support.runner import runner
from tests.support.runner_repo import acme, runner_repo
from tests.support.walk import built, written
from treepos.cli.main import main


def test_the_org_a_test_writes_with_will_declared_builds_with_no_findings() -> None:
    tree, findings = built(acme(teams=[written("team", "devs", github={"name": "devs"})]))
    assert (tree is not None, findings) == (True, [])


def test_the_default_repo_plans_and_exits_0(tmp_path: Path) -> None:
    repo = runner_repo(tmp_path)
    assert main(repo.plan_arguments) == 0
    assert json.loads(repo.plan.read_text(encoding="utf-8"))["ok"] is True


def test_what_a_test_gives_is_written_where_the_runner_reads_it(tmp_path: Path) -> None:
    team = written("team", "devs", github={"name": "devs"})
    repo = runner_repo(tmp_path, org=acme(teams=[team]))
    assert main(repo.plan_arguments) == 0
    plan = json.loads(repo.plan.read_text(encoding="utf-8"))
    assert [(op["op"], op["target"]["name"]) for op in plan["operations"]] == [("create", "devs")]


def test_a_runner_the_test_gives_is_written_instead_of_the_default_ref(tmp_path: Path) -> None:
    repo = runner_repo(tmp_path, runner=runner(organization()))
    assert "ref/file" not in repo.runner.read_text(encoding="utf-8")


def test_text_is_written_as_it_is_so_a_test_can_break_a_file(tmp_path: Path) -> None:
    repo = runner_repo(tmp_path, org="kind: organization\nspec: [", live="orgs: [")
    assert (repo.folder / "org.yaml").read_text(encoding="utf-8") == "kind: organization\nspec: ["
    assert repo.live.read_text(encoding="utf-8") == "orgs: ["


def test_the_live_state_a_test_gives_is_the_one_written(tmp_path: Path) -> None:
    live = live_state(acme={"members": []})
    assert runner_repo(tmp_path, live=live).live.read_text(encoding="utf-8") == live


def test_the_options_name_the_files_each_command_reads_and_writes(tmp_path: Path) -> None:
    repo = runner_repo(tmp_path)
    assert repo.plan_arguments == [
        "plan",
        "--runner",
        str(repo.runner),
        "--live-state",
        str(repo.live),
        "--out",
        str(repo.plan),
    ]
    assert repo.apply_arguments == [
        "apply",
        "--plan",
        str(repo.plan),
        "--runner",
        str(repo.runner),
        "--live-state",
        str(repo.live),
        "--out",
        str(repo.applied),
    ]
    assert repo.folder == repo.runner.parent
