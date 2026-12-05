"""The release workflow's smoke test, which installs the built package and plans a test case, run
here as the workflow runs it, from the installed code: the folders it copies, then its plan. The
workflow runs only on a release tag, so a case moved or its run changed fails here, in CI, rather
than at release."""

import re
import shutil
from pathlib import Path
from typing import Any, cast

import pytest
from ruamel.yaml import YAML

from treepos.cli.main import main

ROOT = Path(__file__).parents[1]
RELEASE = ROOT / ".github" / "workflows" / "release.yml"
SMOKE = "the sdist and the wheel each install and plan a case"
COPIED = re.compile(r"cp -\w+ (tests/cases/\S+?)/?\.? ")
PLAN = re.compile(r"treepos plan (.+?) --out -")


def smoke_step() -> str:
    """The smoke step's script, its continued lines joined."""
    reader: Any = YAML(typ="safe")
    workflow = cast(dict[str, Any], reader.load(RELEASE.read_text(encoding="utf-8")))
    steps = [step for job in workflow["jobs"].values() for step in job.get("steps", [])]
    [script] = [step["run"] for step in steps if step.get("name") == SMOKE]
    return " ".join(cast(str, script).replace("\\\n", " ").split())


def test_the_release_smoke_test_plans_its_case_cleanly(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    script = smoke_step()
    copied = COPIED.findall(script + " ")
    plan = PLAN.search(script)
    assert copied, "the smoke step copies a case"
    assert plan is not None, "the smoke step plans it"
    for folder in copied:
        shutil.copytree(ROOT / folder, tmp_path, dirs_exist_ok=True)
    monkeypatch.chdir(tmp_path)
    assert main(["plan", *plan[1].split(), "--out", "plan.json"]) == 0
