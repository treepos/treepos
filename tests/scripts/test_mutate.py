"""The mutation run's report: which mutants survived, less those that can't change behaviour."""

import json
import os
import shlex
import subprocess
import tomllib
from pathlib import Path

import pytest

from mutate import Survivor, clean, config, in_utf8, own_tests, survivors, unrun

SOURCE = """def is_above(depth: int, other: tuple[str, ...]) -> bool:
    count: int | None = None
    return depth < len(other)
"""
BOUNDED = """é = 1
def at(depth: Annotated[int, Field(ge=1)], é: int, mode: Literal[0, 1]) -> int:
    return depth
"""


def result(row: int, col: int, outcome: str, diff: str = "") -> str:
    """One line of `cosmic-ray dump`: a mutation at `row` and `col`, and what its tests did."""
    item = {
        "mutations": [{"module_path": "m.py", "operator_name": "core/Op", "start_pos": [row, col]}]
    }
    return json.dumps([item, {"test_outcome": outcome, "diff": diff}])


def test_a_mutant_the_tests_kill_isnt_reported() -> None:
    assert survivors([result(3, 17, "killed")], SOURCE) == []


def test_a_mutant_that_survives_is_reported_with_its_line_and_change() -> None:
    was, now = "-    return depth < len(other)", "+    return depth <= len(other)"
    diff = f"--- a/m.py\n+++ b/m.py\n@@ -3 +3 @@\n{was}\n{now}\n"
    assert survivors([result(3, 17, "survived", diff)], SOURCE) == [
        Survivor(3, "core/Op", (was, now))
    ]


def test_a_mutant_in_a_type_annotation_isnt_reported() -> None:
    lines = [result(1, 20, "survived"), result(1, 52, "survived"), result(2, 15, "survived")]
    assert survivors(lines, SOURCE) == []


def test_a_mutant_within_a_call_in_a_type_annotation_is_reported() -> None:
    [survivor] = survivors([result(2, 38, "survived")], BOUNDED)
    assert survivor.line == 2


def test_an_annotation_after_a_multi_byte_character_is_found_by_its_column_in_characters() -> None:
    assert survivors([result(2, 46, "survived")], BOUNDED) == []


def test_a_mutant_of_a_value_in_a_type_annotation_is_reported() -> None:
    [survivor] = survivors([result(2, 65, "survived")], BOUNDED)
    assert survivor.line == 2


def test_a_job_that_hasnt_run_isnt_reported() -> None:
    assert survivors([json.dumps([{"mutations": []}, None])], SOURCE) == []


def test_the_mutants_whose_tests_didnt_run_are_named_by_line_and_operator() -> None:
    unran = json.loads(result(5, 4, "killed"))[0]
    dumped = [
        result(3, 17, "killed"),
        result(3, 17, "survived"),
        result(4, 8, "incompetent"),
        json.dumps([unran, None]),
    ]
    assert unrun(dumped) == [(4, "core/Op"), (5, "core/Op")]


def test_a_job_that_mutates_nothing_names_no_mutant() -> None:
    assert unrun([json.dumps([{"mutations": []}, None])]) == []


def test_the_tests_run_in_pythons_utf8_mode_keeping_the_rest_of_the_environment() -> None:
    assert in_utf8({"PATH": "/bin", "PYTHONUTF8": "0"}) == {"PATH": "/bin", "PYTHONUTF8": "1"}


def test_the_run_mutates_the_module_and_runs_its_tests_with_this_python() -> None:
    python = "C:/Program Files/py/python.exe"
    written = tomllib.loads(
        config("src/treepos/core/paths.py", "tests/core", python=python, timeout=12.5)
    )
    assert written["cosmic-ray"]["module-path"] == "src/treepos/core/paths.py"
    assert written["cosmic-ray"]["timeout"] == 12.5
    assert shlex.split(written["cosmic-ray"]["test-command"]) == [
        python,
        *("-m", "pytest", "-x", "-q", "-p", "no:cacheprovider"),
        "tests/core",
    ]


def test_a_modules_tests_are_the_folder_mirroring_its_package() -> None:
    assert own_tests(Path("src/treepos/core/paths.py")) == "tests/core"
    assert own_tests(Path("src/treepos/kinds/policy/bounds.py")) == "tests/kinds/policy"
    assert own_tests(Path("scripts/mutate.py")) is None


def test_only_a_module_committed_as_it_is_is_clean(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def git(*args: str) -> None:
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True)

    for name in os.environ:
        if name.startswith("GIT_"):  # as a hook sets them, naming the repo it runs in
            monkeypatch.delenv(name)
    monkeypatch.chdir(tmp_path)
    git("init", "-q")
    Path("m.py").write_text("x = 1\n", encoding="utf-8")
    assert not clean("m.py")  # not in git
    git("add", "m.py")
    assert not clean("m.py")  # staged only
    git("commit", "-q", "-m", "m")
    assert clean("m.py")
    Path("m.py").write_text("x = 2\n", encoding="utf-8")
    assert not clean("m.py")
