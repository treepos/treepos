"""The in-memory GitHub's repos, against the repos contract."""

from collections.abc import Iterable

import pytest
from tests.contracts.repos import DEFINED, HANDLE, ORG, OWNER, VALUES, ReposContract, tree_manages
from tests.support.github_data import string_properties

from treepos.adapters.memory_github.repos import ReposReader, ReposWriter
from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.github.repository.model import Repo
from treepos.github.repository.operations import CreateRepo, RepoOperation, SetProperties
from treepos.github.repository.repo_id import RepoId
from treepos.ports.github import Reader, ReadError, Writer, WriteRefused


class TestMemoryRepos(ReposContract):
    def make(
        self, repos: Iterable[Repo], *, defined: Iterable[str] = DEFINED
    ) -> tuple[Reader[Repo], Writer[RepoOperation]]:
        github = MemoryGitHub(orgs=[ORG])
        github.seed_repos(ORG, repos)
        github.properties(ORG).update(string_properties(*defined))
        return ReposReader(github, tree_manages), ReposWriter(github)


def test_repos_holding_a_property_the_org_doesnt_define_are_a_read_error() -> None:
    # A live-state file can hold this; GitHub can't, holding no value of a property not defined.
    reader, _ = TestMemoryRepos().make([Repo("api", properties=VALUES)], defined=[OWNER])
    with pytest.raises(ReadError, match="the org doesn't define"):
        reader.read(ORG)


def test_a_repo_has_no_value_of_a_property_the_org_doesnt_define() -> None:
    _, writer = TestMemoryRepos().make([Repo("api")], defined=[OWNER])
    for operation in (
        SetProperties("api", VALUES, expect={}),
        CreateRepo(Repo("web"), VALUES),
    ):
        with pytest.raises(WriteRefused, match=f"doesn't define the custom properties {HANDLE}"):
            writer.run(ORG, operation)


def test_a_repo_isnt_made_for_an_owner_made_in_another_org() -> None:
    github = MemoryGitHub(orgs=[ORG, "other"])
    for org in (ORG, "other"):
        github.properties(org).update(string_properties(*DEFINED))
    writer = ReposWriter(github)
    writer.run("other", CreateRepo(Repo("api"), VALUES))
    with pytest.raises(WriteRefused, match="repo api wasn't made by this run"):
        writer.run(ORG, CreateRepo(Repo("web"), {OWNER: RepoId("api"), HANDLE: "web"}))
    assert github.repos(ORG) == {}
