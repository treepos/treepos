"""The tree the runner file roots: none where the file holds no runner, or a policy holds it."""

from pathlib import Path

from tests.support.runner import runner
from tests.support.runner_repo import ORG_REF, acme, runner_repo
from tests.support.trees import policy
from tests.support.walk import written

from treepos.core.codes import Code
from treepos.core.paths import NodePath
from treepos.pipeline.runner_folder import runner_folder
from treepos.pipeline.runner_tree import compile_runner

ACME = NodePath(("acme",))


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


def test_a_runner_a_policy_holds_is_never_used(tmp_path: Path) -> None:
    wrapped = written("policy", "around", child=runner(ORG_REF))  # no rules: it denies everything
    repo = runner_repo(tmp_path, runner=wrapped)
    compiled = compile_runner(runner_folder(repo.runner))
    assert compiled.tree is None
    assert Code.POLICY_VIOLATION in {f.code for f in compiled.findings}


def test_a_runner_is_used_where_a_policy_holds_only_a_node_below_it(tmp_path: Path) -> None:
    allows = {"handle": "all", "match": {"kind": "*"}, "writable": ["*"]}
    no_orgs = {"handle": "no-orgs", "match": {"kind": "organization"}, "deny": True}
    repo = runner_repo(tmp_path, runner=policy("around", runner(ORG_REF), allows, no_orgs))
    compiled = compile_runner(runner_folder(repo.runner))
    assert (Code.POLICY_VIOLATION, ACME) in {(f.code, f.node) for f in compiled.findings}
    assert compiled.tree is not None


def test_a_runner_whose_file_refs_one_in_another_repo_is_used_to_sign_in_and_read_it(
    tmp_path: Path,
) -> None:
    main = written("revision/branch", name="main")
    ops = written("ref/repo", "ops", repo="platform-config", path="ops.yaml", at=main)
    repo = runner_repo(tmp_path, runner=runner(acme(teams=[ops])))
    compiled = compile_runner(runner_folder(repo.runner))
    assert Code.REF_UNREADABLE in {f.code for f in compiled.findings}
    assert compiled.tree is not None
