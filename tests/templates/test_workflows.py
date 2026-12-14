"""The workflow templates a runner repo is given (docs/actions.md): the pointer, which names the
treepos version and its dependencies' date, and the `build.yml` it calls in the same repo, whose
jobs install that version from PyPI. Every action they use is pinned by SHA, and every job runs in
the environment the pointer names."""

import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, cast

import pytest
from ruamel.yaml import YAML

from treepos.cli.main import main
from treepos.pipeline.tree.top_file import TOP_FILE

ROOT = Path(__file__).parents[2]
TEMPLATES = ROOT / "src" / "treepos" / "templates"
LOCAL_BUILD = "./.github/workflows/build.yml"
PINNED = re.compile(r"[\w.-]+/[\w.-]+(/[\w./-]+)?@[0-9a-f]{40}")


def load(path: Path) -> dict[str, Any]:
    reader: Any = YAML(typ="safe")
    return cast(dict[str, Any], reader.load(path.read_text(encoding="utf-8")))


def uses(node: object) -> list[str]:
    """Every `uses:` in a workflow, at any depth."""
    if isinstance(node, dict):
        mapping = cast(dict[str, object], node)
        own = mapping.get("uses")
        found = [own] if isinstance(own, str) else []
        return found + [u for value in mapping.values() for u in uses(value)]
    if isinstance(node, list):
        return [u for item in cast(list[object], node) for u in uses(item)]
    return []


def actions(name: str) -> list[str]:
    """The actions a template uses, the repo's own `build.yml` aside."""
    return [u for u in uses(load(TEMPLATES / name)) if u != LOCAL_BUILD]


def build_jobs() -> list[dict[str, Any]]:
    return list(load(TEMPLATES / "build.yml")["jobs"].values())


@pytest.mark.parametrize("name", ["pointer.yml", "build.yml"])
def test_every_action_a_template_uses_is_pinned_by_sha(name: str) -> None:
    assert all(PINNED.fullmatch(u) for u in actions(name)), actions(name)


def test_the_pointer_calls_the_repos_own_build_with_its_secrets_and_version() -> None:
    (job,) = load(TEMPLATES / "pointer.yml")["jobs"].values()
    assert job["uses"] == LOCAL_BUILD
    assert job["secrets"] == "inherit"
    assert job["with"]["version"] == "TREEPOS_VERSION"
    assert job["with"]["dependencies-as-of"] == "TREEPOS_DEPENDENCIES_AS_OF"


def test_every_build_job_runs_in_the_environment_the_pointer_names() -> None:
    assert all(job["environment"] == "${{ inputs.environment }}" for job in build_jobs())


def steps_where(job: dict[str, Any], test: str) -> list[dict[str, Any]]:
    return [step for step in job["steps"] if test in step.get("run", "") + str(step.get("env", {}))]


def test_every_build_job_installs_the_pointers_version_and_dependencies_without_secrets() -> None:
    for job in build_jobs():
        (install,) = steps_where(job, "uv tool install")
        assert install["env"] == {
            "TREEPOS_VERSION": "${{ inputs.version }}",
            "TREEPOS_AS_OF": "${{ inputs.dependencies-as-of }}",
        }
        assert '--exclude-newer "$TREEPOS_AS_OF"' in install["run"]
        assert "--exclude-newer-package treepos=" in install["run"]
        assert '"treepos==$TREEPOS_VERSION"' in install["run"]


# Git for Windows has a bash, but the `bash` Windows finds first can be WSL's.
runs_bash = pytest.mark.skipif(sys.platform == "win32", reason="the jobs run on Linux")


def script(step: dict[str, Any], tmp_path: Path, **env: str) -> tuple[int, str]:
    """A step's script, run as Actions runs it: how it exits, and what it adds to the job
    summary."""
    summary = tmp_path / "summary.md"
    summary.touch()
    ran = subprocess.run(
        ["bash", "-e", "-c", step["run"]],
        env={**os.environ, "GITHUB_STEP_SUMMARY": str(summary), **env},
        check=False,
    )
    return ran.returncode, summary.read_text(encoding="utf-8")


def plan_fails() -> dict[str, Any]:
    (step,) = steps_where(load(TEMPLATES / "build.yml")["jobs"]["plan"], 'exit "$TREEPOS_CODE"')
    return step


@runs_bash
def test_a_plan_with_errors_and_changes_fails_saying_the_rest_is_still_applied(
    tmp_path: Path,
) -> None:
    code, summary = script(plan_fails(), tmp_path, TREEPOS_CODE="1", TREEPOS_CHANGES="true")
    assert code == 1
    assert "still applied" in summary


@runs_bash
@pytest.mark.parametrize("changes", ["false", ""], ids=["nothing to apply", "no plan made"])
def test_a_failed_plan_with_nothing_to_apply_says_nothing_of_the_rest(
    changes: str, tmp_path: Path
) -> None:
    ran = script(plan_fails(), tmp_path, TREEPOS_CODE="2", TREEPOS_CHANGES=changes)
    assert ran == (2, "")


def test_only_the_step_running_treepos_has_a_secret_the_key_it_names_and_installs_nothing() -> None:
    for job in build_jobs():
        (runs,) = steps_where(job, "secrets.")
        assert "uv " not in runs["run"]
        assert "treepos " in runs["run"]
        assert all(f"env:{name}" in runs["run"] for name in runs["env"])


def test_build_plans_the_top_file_by_its_conventional_name() -> None:
    scripts = " ".join(s.get("run", "") for job in build_jobs() for s in job["steps"])
    assert f"treepos plan {TOP_FILE} " in scripts


def test_the_apply_job_checks_nothing_out_as_the_plan_names_its_org() -> None:
    apply = load(TEMPLATES / "build.yml")["jobs"]["apply"]
    assert not any("checkout" in step.get("uses", "") for step in apply["steps"])


def test_every_setting_build_gives_is_one_the_cli_reads(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["plan", "--help"]) == 0
    read = set(re.findall(r"\$(TREEPOS_[A-Z_]+)", capsys.readouterr().out))
    assert set(load(TEMPLATES / "build.yml")["env"]) <= read


def test_the_pointer_passes_exactly_the_inputs_build_takes() -> None:
    (job,) = load(TEMPLATES / "pointer.yml")["jobs"].values()
    inputs = load(TEMPLATES / "build.yml")["on"]["workflow_call"]["inputs"]
    required = {name for name, spec in inputs.items() if spec.get("required")}
    assert required <= set(job["with"]) <= set(inputs)


@pytest.mark.parametrize("command", ["plan", "apply"])
def test_every_flag_build_passes_is_one_the_cli_takes(
    command: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main([command, "--help"]) == 0
    known = set(re.findall(r"--[a-z][a-z-]*", capsys.readouterr().out))
    assert set(re.findall(r"--[a-z][a-z-]*", running(command))) <= known


@pytest.mark.parametrize("command", ["plan", "apply"])
def test_each_command_adds_its_summary_to_the_jobs(command: str) -> None:
    assert '--summary "$GITHUB_STEP_SUMMARY"' in running(command)


def running(command: str) -> str:
    """The line in build.yml running `treepos <command>`, with the lines it continues onto."""
    scripts = " ".join(s.get("run", "") for job in build_jobs() for s in job["steps"])
    line = re.search(rf"treepos {command} (?:\\\n|[^\n])*", scripts)
    assert line, f"build.yml never runs `treepos {command}`"
    return line.group()


@pytest.mark.parametrize("name", ["pointer.yml", "build.yml"])
def test_the_templates_pin_each_action_as_this_repos_workflows_do(name: str) -> None:
    """Dependabot updates the pins in .github/workflows but not in the templates, so a bump there
    fails here until the templates follow it."""
    ours = {
        u.split("@")[0]: u
        for path in (ROOT / ".github" / "workflows").glob("*.yml")
        for u in uses(load(path))
    }
    stale = [u for u in actions(name) if ours.get(u.split("@")[0]) != u]
    assert not stale, f"{name} pins {stale}, unlike .github/workflows"
