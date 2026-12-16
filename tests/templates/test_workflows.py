"""The workflow templates a runner repo is given (docs/actions.md): the pointer, which names the
treepos version, its dependencies' date and the run's settings, and the jobs file it calls in the
same repo, `treepos-build.yml`, the same in every runner repo, whose jobs install that version from
PyPI. Every action they use is pinned by SHA, and every job runs in the environment the pointer
names."""

import argparse
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Any, cast

import pytest
from ruamel.yaml import YAML

from treepos.cli import options, plan
from treepos.cli.main import main
from treepos.pipeline.sign_in.credential import fine_grained_pat
from treepos.pipeline.sign_in.live import LiveGitHub
from treepos.pipeline.tree.top_file import TOP_FILE

ROOT = Path(__file__).parents[2]
TEMPLATES = ROOT / "src" / "treepos" / "templates"
JOBS = "treepos-build.yml"  # the jobs file the pointer calls
LOCAL_BUILD = f"./.github/workflows/{JOBS}"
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
    """The actions a template uses, the repo's own jobs file aside."""
    return [u for u in uses(load(TEMPLATES / name)) if u != LOCAL_BUILD]


def build_jobs() -> list[dict[str, Any]]:
    return list(load(TEMPLATES / JOBS)["jobs"].values())


@pytest.mark.parametrize("name", ["pointer.yml", JOBS])
def test_every_action_a_template_uses_is_pinned_by_sha(name: str) -> None:
    assert all(PINNED.fullmatch(u) for u in actions(name)), actions(name)


def test_the_pointer_runs_on_a_merge_to_the_config_or_either_workflow() -> None:
    push = load(TEMPLATES / "pointer.yml")["on"]["push"]
    assert push["branches"] == ["main"]
    workflows = {".github/workflows/treepos.yml", LOCAL_BUILD.removeprefix("./")}
    assert set(push["paths"]) == {".treepos/**", *workflows}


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
    (step,) = steps_where(load(TEMPLATES / JOBS)["jobs"]["plan"], 'exit "$TREEPOS_CODE"')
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


def test_only_the_step_running_treepos_has_secrets_the_keys_it_names_and_installs_nothing() -> None:
    for job in build_jobs():
        (runs,) = steps_where(job, "secrets.")
        assert "uv " not in runs["run"]
        assert "treepos " in runs["run"]
        assert all(f"env:{name}" in runs["run"] for name in runs["env"])


def test_build_plans_the_top_file_by_its_conventional_name() -> None:
    scripts = " ".join(s.get("run", "") for job in build_jobs() for s in job["steps"])
    assert f"treepos plan {TOP_FILE} " in scripts


def test_the_apply_job_checks_nothing_out_as_the_plan_names_its_org() -> None:
    apply = load(TEMPLATES / JOBS)["jobs"]["apply"]
    assert not any("checkout" in step.get("uses", "") for step in apply["steps"])


def test_every_setting_build_gives_is_one_the_cli_reads(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["plan", "--help"]) == 0
    read = set(re.findall(r"\$(TREEPOS_[A-Z_]+)", capsys.readouterr().out))
    assert set(load(TEMPLATES / JOBS)["env"]) <= read


def test_the_pointer_passes_exactly_the_inputs_build_takes() -> None:
    (job,) = load(TEMPLATES / "pointer.yml")["jobs"].values()
    inputs = load(TEMPLATES / JOBS)["on"]["workflow_call"]["inputs"]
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
    """The line in the jobs file running `treepos <command>`, with the lines it continues onto."""
    scripts = " ".join(s.get("run", "") for job in build_jobs() for s in job["steps"])
    line = re.search(rf"treepos {command} (?:\\\n|[^\n])*", scripts)
    assert line, f"{JOBS} never runs `treepos {command}`"
    return line.group()


def test_the_jobs_file_takes_every_setting_from_its_inputs() -> None:
    build = load(TEMPLATES / JOBS)
    inputs = build["on"]["workflow_call"]["inputs"]
    taken = {f"${{{{ inputs.{name} }}}}" for name in inputs}
    assert set(build["env"].values()) <= taken


def test_only_the_version_and_its_date_must_be_given() -> None:
    inputs = load(TEMPLATES / JOBS)["on"]["workflow_call"]["inputs"]
    required = {name for name, spec in inputs.items() if spec.get("required")}
    assert required == {"version", "dependencies-as-of"}


@pytest.mark.parametrize("command", ["plan", "apply"])
def test_each_next_keys_place_is_given_only_when_its_own_secret_is_set(command: str) -> None:
    guards = re.findall(r"\$\{(\w+):\+--(?:token|app-key) env:(\w+)\}", running(command))
    assert guards == [
        ("TREEPOS_TOKEN_NEXT", "TREEPOS_TOKEN_NEXT"),
        ("TREEPOS_APP_KEY_NEXT", "TREEPOS_APP_KEY_NEXT"),
    ]


def test_the_jobs_files_defaults_sign_in_with_the_token_though_both_key_places_are_given() -> None:
    build = load(TEMPLATES / JOBS)
    inputs = build["on"]["workflow_call"]["inputs"]
    given = {name: spec.get("default", "") for name, spec in inputs.items()}
    environ = {  # each `${{ inputs.<name> }}`, as the test above checks
        variable: given[value.removeprefix("${{ inputs.").removesuffix(" }}")]
        for variable, value in build["env"].items()
    }
    arguments = parse_plan(running("plan"), environ)
    assert options.live_source(arguments) == LiveGitHub(fine_grained_pat(["TREEPOS_TOKEN"]))


@pytest.mark.parametrize("command", ["plan", "apply"])
def test_each_command_is_given_a_next_keys_place_before_the_one_it_replaces(command: str) -> None:
    line = running(command)
    assert re.findall(r"--token env:\w+", line) == [
        "--token env:TREEPOS_TOKEN_NEXT",
        "--token env:TREEPOS_TOKEN",
    ]
    assert re.findall(r"--app-key env:\w+", line) == [
        "--app-key env:TREEPOS_APP_KEY_NEXT",
        "--app-key env:TREEPOS_APP_KEY",
    ]


def test_the_step_running_treepos_has_all_four_keys_secrets_in_its_env() -> None:
    names = {"TREEPOS_TOKEN", "TREEPOS_TOKEN_NEXT", "TREEPOS_APP_KEY", "TREEPOS_APP_KEY_NEXT"}
    for job in build_jobs():
        (runs,) = steps_where(job, "secrets.")
        assert runs["env"] == {name: f"${{{{ secrets.{name} }}}}" for name in names}


def keys_passed(command: str, tmp_path: Path, **next_keys: str) -> dict[str, list[str]]:
    """Each key flag's places in the `treepos` call the job's step makes when bash runs it, with
    the `_NEXT` secrets as `next_keys` gives them, empty as Actions leaves a secret that isn't
    set."""
    (step,) = steps_where(load(TEMPLATES / JOBS)["jobs"][command], "secrets.")
    outputs = {name: str(tmp_path / name) for name in ("GITHUB_OUTPUT", "GITHUB_STEP_SUMMARY")}
    workflow = {"GITHUB_REPOSITORY_ID": "1", "GITHUB_RUN_ID": "2", **outputs}
    given = {"TREEPOS_TOKEN_NEXT": "", "TREEPOS_APP_KEY_NEXT": "", **next_keys}
    ran = subprocess.run(
        ["bash", "-e", "-c", "treepos() { printf '%s\\n' \"$@\"; }\n" + step["run"]],
        env={**os.environ, **workflow, **given},
        capture_output=True,
        text=True,
        check=True,
    )
    words = ran.stdout.split("\n")
    return {
        flag: [words[i + 1] for i, word in enumerate(words) if word == flag]
        for flag in ("--token", "--app-key")
    }


@runs_bash
@pytest.mark.parametrize("command", ["plan", "apply"])
def test_bash_passes_a_next_key_that_is_set_before_the_one_it_replaces(
    command: str, tmp_path: Path
) -> None:
    passed = keys_passed(command, tmp_path, TREEPOS_TOKEN_NEXT="n", TREEPOS_APP_KEY_NEXT="n")
    assert passed == {
        "--token": ["env:TREEPOS_TOKEN_NEXT", "env:TREEPOS_TOKEN"],
        "--app-key": ["env:TREEPOS_APP_KEY_NEXT", "env:TREEPOS_APP_KEY"],
    }


@runs_bash
@pytest.mark.parametrize("command", ["plan", "apply"])
def test_bash_passes_no_next_key_that_isnt_set(command: str, tmp_path: Path) -> None:
    assert keys_passed(command, tmp_path) == {
        "--token": ["env:TREEPOS_TOKEN"],
        "--app-key": ["env:TREEPOS_APP_KEY"],
    }


def parse_plan(line: str, environ: dict[str, str]) -> argparse.Namespace:
    """The jobs file's `treepos plan` line as the CLI parses it when no `_NEXT` secret is set, so
    each `${..._NEXT:+<flags>}` is nothing, its settings read from `environ`, each workflow
    variable it names given a value. Bash's own expansion is tested where bash runs."""
    workflow = {"GITHUB_REPOSITORY_ID": "1", "GITHUB_RUN_ID": "2", "GITHUB_OUTPUT": "o"}
    expanded = re.sub(r"\$\{\w+_NEXT:\+[^}]*\}", "", line)
    command = expanded.split("||")[0].replace("\\\n", " ")
    argv = [workflow.get(word.removeprefix("$"), word) for word in shlex.split(command)[2:]]
    parser = argparse.ArgumentParser()
    plan.add(parser.add_subparsers())
    arguments = parser.parse_args(["plan", *argv])
    options.with_variables(arguments, environ)
    return arguments
