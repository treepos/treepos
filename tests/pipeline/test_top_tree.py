"""The tree read from the top file: its org alone first, following no ref, then the whole tree."""

from pathlib import Path

from tests.support.runner_repo import acme, runner_repo
from tests.support.walk import written

from treepos.adapters.memory_source import MemorySource
from treepos.core.codes import Code
from treepos.core.files import Branch
from treepos.core.paths import NodePath
from treepos.framework.built import Built
from treepos.pipeline.top_file import top_file
from treepos.pipeline.top_source import OtherRepos
from treepos.pipeline.top_tree import compile_top, top_org

ACME = NodePath(("acme",))
BESIDE = written("ref/file", "devs", file="devs.yaml")
ELSEWHERE = written(
    "ref/repo",
    "ops",
    repo="platform-config",
    path="teams/ops.yaml",
    at=written("revision/branch", name="main"),
)
ON_GITHUB = MemorySource(
    {
        "acme/platform-config": {
            Branch("main"): {
                "teams/ops.yaml": "kind: team\nhandle: ops\nspec: {github: {name: ops}}\n"
            }
        }
    }
)


def teams(org: Built) -> list[Built]:
    return [child.built for child in org.children if child.at.parts[0] == "teams"]


def test_the_top_org_is_read_alone_reading_none_of_its_refs(tmp_path: Path) -> None:
    repo = runner_repo(tmp_path, org=acme(teams=[BESIDE]))  # devs.yaml isn't there
    read = top_org(top_file(repo.top))
    assert read.org is not None
    assert (read.org.node, read.findings) == (ACME, ())
    assert teams(read.org) == []  # the team's ref, which isn't followed


def test_a_top_file_holding_another_kind_is_invalid_and_holds_no_org(tmp_path: Path) -> None:
    repo = runner_repo(tmp_path, org=written("team", "devs", github={"name": "devs"}))
    read = top_org(top_file(repo.top))
    assert read.org is None
    [invalid] = read.findings
    assert (invalid.code, invalid.node) == (Code.TOP_FILE_INVALID, NodePath())
    assert invalid.params["problem"] == "the top file holds team, not organization"


def test_an_org_that_cant_be_read_has_its_own_findings(tmp_path: Path) -> None:
    read = top_org(top_file(runner_repo(tmp_path, org="kind: organization\nspec: [").top))
    assert read.org is None
    assert [f.code for f in read.findings] == [Code.RENDER_ERROR]


def test_an_org_a_policy_wraps_is_the_top_org(tmp_path: Path) -> None:
    repo = runner_repo(tmp_path, org=written("policy", "around", child=acme()))
    read = top_org(top_file(repo.top))
    assert read.org is not None
    assert read.org.node == ACME


def test_the_whole_tree_is_read_from_the_top_file_its_findings_the_top_orgs_nodes(
    tmp_path: Path,
) -> None:
    broken = written("team", "devs", github={"name": "devs"}, colour="red")
    repo = runner_repo(tmp_path, org=acme(teams=[broken]))
    compiled = compile_top(top_file(repo.top), ACME)
    assert compiled.value is not None
    assert {(f.code, f.node) for f in compiled.findings} == {(Code.UNKNOWN_FIELD, ACME)}


def test_once_signed_in_another_repo_is_read_from_github(tmp_path: Path) -> None:
    repo = runner_repo(tmp_path, org=acme(teams=[ELSEWHERE]))
    compiled = compile_top(top_file(repo.top), ACME, OtherRepos(ON_GITHUB, "acme"))
    assert compiled.value is not None
    assert compiled.findings == ()
    assert [str(team.placed.handle) for team in teams(compiled.value)] == ["ops"]


def test_signed_in_to_nothing_another_repo_is_unresolved(tmp_path: Path) -> None:
    repo = runner_repo(tmp_path, org=acme(teams=[ELSEWHERE]))
    compiled = compile_top(top_file(repo.top), ACME)
    assert Code.REF_UNREADABLE in {f.code for f in compiled.findings}
