"""The in-memory GitHub's repos, against the repos contract."""

from collections.abc import Iterable

import pytest
from tests.contracts.repos import MARKS, ORG, PLACING, ReposContract

from treepos.adapters.memory_github.repos import ReposReader, ReposWriter
from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.github.repository.marks import PROPERTIES
from treepos.github.repository.model import Repo
from treepos.github.repository.operations import CreateRepo, RepoOperation, SetMarks
from treepos.ports.github import Reader, ReadError, Writer, WriteRefused


class TestMemoryRepos(ReposContract):
    def make(
        self, repos: Iterable[Repo], *, marked: bool = True
    ) -> tuple[Reader[Repo], Writer[RepoOperation]]:
        github = MemoryGitHub(orgs=[ORG])
        github.seed_repos(ORG, repos)
        if marked:
            github.properties(ORG).update(PROPERTIES)
        return ReposReader(github, PLACING), ReposWriter(github)


def test_a_repo_isnt_marked_where_the_org_doesnt_define_the_marks() -> None:
    _, writer = TestMemoryRepos().make([Repo("api")], marked=False)
    for operation in (SetMarks("api", MARKS, expect={}), CreateRepo(Repo("web", marks=MARKS))):
        with pytest.raises(WriteRefused, match="doesn't define treepos's custom properties"):
            writer.run(ORG, operation)


def test_repos_read_for_no_tree_are_a_read_error_as_they_cant_be_placed() -> None:
    github = MemoryGitHub(orgs=[ORG])
    assert ReposReader(github, None).read(ORG) == {}
    github.seed_repos(ORG, [Repo("api")])
    with pytest.raises(ReadError, match="runner repo isn't named"):
        ReposReader(github, None).read(ORG)
