"""Where a run reads the tree's files: the runner's folder from disk, other repos from GitHub, a
repo named alone in the tree's org."""

from pathlib import Path

import pytest
from tests.support.runner_repo import runner_repo

from treepos.adapters.memory_source import MemorySource
from treepos.core.files import Branch, FileAt
from treepos.pipeline.runner_folder import runner_folder
from treepos.pipeline.runner_source import OtherRepos, RunnerSource
from treepos.ports.source import NoRepo, SourceError

ELSEWHERE = FileAt("platform-config", Branch("main"), "teams/devs.yaml")
ON_GITHUB = MemorySource(
    {"acme/platform-config": {Branch("main"): {ELSEWHERE.path: "kind: team\n"}}}
)


def test_the_runners_folder_is_read_from_disk_and_another_repo_from_github(tmp_path: Path) -> None:
    repo = runner_repo(tmp_path)
    runner = runner_folder(repo.runner)
    source = RunnerSource(runner, OtherRepos(ON_GITHUB, "acme"))
    on_disk = (repo.folder / "org.yaml").read_bytes().decode("utf-8")
    assert source.read(runner.file.beside("org.yaml")) == on_disk
    assert source.read(ELSEWHERE) == "kind: team\n"


def test_a_repo_named_with_its_owner_is_read_as_named(tmp_path: Path) -> None:
    runner = runner_folder(runner_repo(tmp_path).runner)
    source = RunnerSource(runner, OtherRepos(ON_GITHUB, "web"))
    named = FileAt("acme/platform-config", ELSEWHERE.revision, ELSEWHERE.path)
    assert source.read(named) == "kind: team\n"


@pytest.mark.parametrize(
    ("repo", "asked"),
    [("data", "acme/data"), ("shared/data", "shared/data")],
    ids=["named alone", "named with its owner"],
)
def test_a_repo_is_asked_for_in_the_trees_org_unless_named_with_its_owner(
    tmp_path: Path, repo: str, asked: str
) -> None:
    runner = runner_folder(runner_repo(tmp_path).runner)
    source = RunnerSource(runner, OtherRepos(ON_GITHUB, "acme"))
    with pytest.raises(NoRepo) as error:
        source.read(FileAt(repo, ELSEWHERE.revision, ELSEWHERE.path))
    assert error.value.repo == asked


def test_another_repo_with_no_github_signed_in_to_is_unresolved_saying_why(tmp_path: Path) -> None:
    with pytest.raises(SourceError, match="live-state file doesn't sign in"):
        RunnerSource(runner_folder(runner_repo(tmp_path).runner)).read(ELSEWHERE)


@pytest.mark.parametrize(
    ("repo", "in_org"),
    [("acme/data", True), ("ACME/data", True), ("shared/data", False), ("data", False)],
    ids=["the org", "the org in another case", "another owner", "no owner"],
)
def test_a_repo_is_in_the_trees_org_if_its_owner_is_that_org(repo: str, in_org: bool) -> None:
    assert OtherRepos(ON_GITHUB, "acme").in_org(repo) is in_org
