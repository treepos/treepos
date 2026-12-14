"""The tree read once, from the top file down."""

import json
from pathlib import Path

from tests.support.runner_repo import acme, runner_repo
from tests.support.walk import written

from treepos.adapters.memory_source import MemorySource
from treepos.core.codes import Code
from treepos.core.files import Branch
from treepos.core.paths import NodePath
from treepos.framework.built import Built
from treepos.pipeline.tree.read import compile_top
from treepos.pipeline.tree.top_file import top_file

ACME = NodePath(("acme",))
ELSEWHERE = written(
    "ref/repo",
    "ops",
    repo="platform-config",
    path="teams/ops.yaml",
    at=written("revision/branch", name="main"),
)
MAIN = written("revision/branch", name="main")
OPS = "kind: team\nhandle: ops\nspec: {github: {name: ops}}\n"
ON_GITHUB = MemorySource({"acme/platform-config": {Branch("main"): {"teams/ops.yaml": OPS}}})


def teams(org: Built) -> list[Built]:
    return [child.built for child in org.children if child.at.parts[0] == "teams"]


def test_a_top_file_holding_another_kind_is_the_mismatch_any_field_gives(tmp_path: Path) -> None:
    repo = runner_repo(tmp_path, org=written("team", "devs", github={"name": "devs"}))
    compiled = compile_top(top_file(repo.top))
    assert compiled.value is None
    [invalid] = compiled.findings
    assert (invalid.code, invalid.node) == (Code.SCHEMA_INVALID, NodePath())
    assert invalid.file == top_file(repo.top).file
    assert invalid.params["problem"] == "this field holds organization, not team"
    assert invalid.line == 1


def test_a_top_file_holding_another_kind_under_a_policy_is_the_same_mismatch(
    tmp_path: Path,
) -> None:
    team = written("team", "devs", github={"name": "devs"})
    repo = runner_repo(tmp_path, org=written("policy", "around", child=team))
    compiled = compile_top(top_file(repo.top))
    assert compiled.value is None
    assert [(f.code, f.node) for f in compiled.findings] == [(Code.SCHEMA_INVALID, NodePath())]


def test_an_org_that_cant_be_read_has_its_own_findings(tmp_path: Path) -> None:
    repo = runner_repo(tmp_path, org="kind: organization\nspec: [")
    compiled = compile_top(top_file(repo.top))
    assert compiled.value is None
    assert [f.code for f in compiled.findings] == [Code.RENDER_ERROR]


def test_an_org_a_policy_wraps_is_the_top_org(tmp_path: Path) -> None:
    repo = runner_repo(tmp_path, org=written("policy", "around", child=acme()))
    compiled = compile_top(top_file(repo.top))
    assert compiled.value is not None
    assert compiled.value.node == ACME


def test_the_whole_tree_is_read_from_the_top_file_its_findings_the_top_orgs_nodes(
    tmp_path: Path,
) -> None:
    broken = written("team", "devs", github={"name": "devs"}, colour="red")
    repo = runner_repo(tmp_path, org=acme(teams=[broken]))
    compiled = compile_top(top_file(repo.top))
    assert compiled.value is not None
    assert {(f.code, f.node) for f in compiled.findings} == {(Code.UNKNOWN_FIELD, ACME)}


def test_once_signed_in_a_repo_named_on_its_own_is_read_from_the_top_orgs_github(
    tmp_path: Path,
) -> None:
    repo = runner_repo(tmp_path, org=acme(teams=[ELSEWHERE]))
    compiled = compile_top(top_file(repo.top), ON_GITHUB)
    assert compiled.value is not None
    assert compiled.findings == ()
    assert [str(team.placed.handle) for team in teams(compiled.value)] == ["ops"]


def test_signed_in_to_nothing_another_repo_is_unresolved_named_in_full(tmp_path: Path) -> None:
    repo = runner_repo(tmp_path, org=acme(teams=[ELSEWHERE]))
    compiled = compile_top(top_file(repo.top))
    [unreadable] = [f for f in compiled.findings if f.code is Code.REF_UNREADABLE]
    assert unreadable.params["file"].startswith("acme/platform-config")


def test_a_repo_in_the_top_orgs_github_doesnt_have_may_be_one_the_tree_makes(
    tmp_path: Path,
) -> None:
    missing = written("ref/repo", "ops", repo="not-made-yet", path="ops.yaml", at=MAIN)
    repo = runner_repo(tmp_path, org=acme(teams=[missing]))
    compiled = compile_top(top_file(repo.top), ON_GITHUB)
    assert Code.REF_REPO_MISSING in {f.code for f in compiled.findings}


def test_a_top_file_holding_another_kind_holds_no_tree_its_one_finding_saying_so(
    tmp_path: Path,
) -> None:
    config = written("ref/file", "api", file="missing.yaml")  # not there, and never the tree's
    api = written("repository", "api", github={"name": "api"}, config=config)
    repo = runner_repo(tmp_path, org=api)
    compiled = compile_top(top_file(repo.top), ON_GITHUB)
    assert compiled.value is None
    assert [(f.code, f.node) for f in compiled.findings] == [(Code.SCHEMA_INVALID, NodePath())]


def test_an_org_the_top_file_holds_that_isnt_valid_is_held_at_its_own_node(
    tmp_path: Path,
) -> None:
    broken = acme(colour="red")  # a field no org has
    compiled = compile_top(top_file(runner_repo(tmp_path, org=broken).top))
    assert compiled.value is None
    assert {(f.code, f.node) for f in compiled.findings} == {(Code.UNKNOWN_FIELD, ACME)}


def test_a_top_file_holding_just_a_ref_reads_the_org_from_its_file_naming_repos_in_it(
    tmp_path: Path,
) -> None:
    org = written("ref/repo", "acme", repo="acme/org-config", path="org.yaml", at=MAIN)
    org_file = json.dumps(acme(teams=[ELSEWHERE]))  # ELSEWHERE names its repo on its own
    github = MemorySource(
        {
            "acme/org-config": {Branch("main"): {"org.yaml": org_file}},
            "acme/platform-config": {Branch("main"): {"teams/ops.yaml": OPS}},
        }
    )
    compiled = compile_top(top_file(runner_repo(tmp_path, org=org).top), github)
    assert compiled.findings == ()
    assert compiled.value is not None
    assert compiled.value.node == ACME
    assert [str(team.placed.handle) for team in teams(compiled.value)] == ["ops"]
