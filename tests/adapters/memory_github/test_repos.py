"""The in-memory GitHub's repos, against the repos contract."""

from collections.abc import Iterable
from dataclasses import replace

import pytest
from tests.contracts.repos import MARKS, ORG, ReposContract, tree_manages

from treepos.adapters.memory_github.repos import ReposReader, ReposWriter
from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.github.repository.marks import PROPERTIES
from treepos.github.repository.model import Repo
from treepos.github.repository.operations import CreateRepo, RepoOperation, SetMarks
from treepos.github.repository.owner import PendingOwner
from treepos.ports.github import Reader, ReadError, Writer, WriteRefused


class TestMemoryRepos(ReposContract):
    def make(
        self, repos: Iterable[Repo], *, marked: bool = True
    ) -> tuple[Reader[Repo], Writer[RepoOperation]]:
        github = MemoryGitHub(orgs=[ORG])
        github.seed_repos(ORG, repos)
        if marked:
            github.properties(ORG).update(PROPERTIES)
        return ReposReader(github, tree_manages), ReposWriter(github)


def test_repos_marked_where_the_org_doesnt_define_the_marks_are_a_read_error() -> None:
    # A live-state file can hold this; GitHub can't, holding no value of a property not defined.
    reader, _ = TestMemoryRepos().make([Repo("api", marks=MARKS)], marked=False)
    with pytest.raises(ReadError, match="mark propert"):
        reader.read(ORG)


def test_a_repo_isnt_marked_where_the_org_doesnt_define_the_marks() -> None:
    _, writer = TestMemoryRepos().make([Repo("api")], marked=False)
    for operation in (SetMarks("api", MARKS, expect={}), CreateRepo(Repo("web", marks=MARKS))):
        with pytest.raises(WriteRefused, match="doesn't define treepos's custom properties"):
            writer.run(ORG, operation)


def test_a_repo_isnt_made_for_an_owner_made_in_another_org() -> None:
    github = MemoryGitHub(orgs=[ORG, "other"])
    for org in (ORG, "other"):
        github.properties(org).update(PROPERTIES)
    writer = ReposWriter(github)
    writer.run("other", CreateRepo(Repo("api", marks=MARKS)))
    with pytest.raises(WriteRefused, match="repo api, wasn't made by this run"):
        writer.run(ORG, CreateRepo(Repo("web", marks=replace(MARKS, owner=PendingOwner("api")))))
    assert github.repos(ORG) == {}
