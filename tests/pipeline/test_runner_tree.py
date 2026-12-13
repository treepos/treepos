"""The tree the runner file roots: none where the file holds no runner."""

from pathlib import Path

from tests.support.runner import runner
from tests.support.runner_repo import ORG_REF, acme, runner_repo
from tests.support.walk import written

from treepos.core.codes import Code
from treepos.pipeline.runner_folder import runner_folder
from treepos.pipeline.runner_tree import compile_runner


def test_a_runner_file_holding_another_kind_is_an_invalid_runner_object(tmp_path: Path) -> None:
    repo = runner_repo(tmp_path, runner=acme())
    compiled = compile_runner(runner_folder(repo.runner))
    assert Code.RUNNER_OBJECT_INVALID in {f.code for f in compiled.findings}
    assert compiled.tree is None


def test_a_runner_file_holding_a_ref_is_refused_as_holding_no_runner(tmp_path: Path) -> None:
    repo = runner_repo(tmp_path, runner=ORG_REF)
    compiled = compile_runner(runner_folder(repo.runner))
    assert compiled.tree is None
    [invalid] = [f for f in compiled.findings if f.code is Code.RUNNER_OBJECT_INVALID]
    assert invalid.params["problem"] == "the runner file holds ref/file, not runner"


def test_a_runner_file_holding_a_policy_around_the_runner_is_refused(tmp_path: Path) -> None:
    wrapped = written("policy", "around", child=runner(ORG_REF))
    repo = runner_repo(tmp_path, runner=wrapped)
    compiled = compile_runner(runner_folder(repo.runner))
    assert compiled.tree is None
    codes = {f.code for f in compiled.findings}  # a policy with no rules denies everything
    assert {Code.POLICY_VIOLATION, Code.RUNNER_OBJECT_INVALID} <= codes
