"""Which repos a tree reads in full: those it manages, told to the adapter, which knows no tree."""

from collections.abc import Mapping

from tests.support.repo import MARKS, RUN, repo

from treepos.adapters.memory_github.repos import ReposReader
from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.github.repository.marks import PROPERTIES
from treepos.github.repository.model import Repo
from treepos.github.repository.provider import ProviderSettings
from treepos.pipeline.read_in_full import read_in_full

UNLISTED = ProviderSettings(delete_branch_on_merge=True)  # only the repo read alone holds it


def read() -> Mapping[str, Repo]:
    """The repos of acme, api the tree's and web nobody's, as the tree reads them."""
    github = MemoryGitHub(orgs=["acme"])
    repos = [repo("api", marks=MARKS, provider=UNLISTED), repo("web", provider=UNLISTED)]
    github.seed_repos("acme", repos)
    github.properties("acme").update(PROPERTIES)
    return ReposReader(github, read_in_full(RUN)).read("acme")


def test_only_a_repo_the_tree_manages_is_read_in_full() -> None:
    settings = {at: each.provider.delete_branch_on_merge for at, each in read().items()}
    assert settings == {"api": True, "web": None}
