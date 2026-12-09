"""The repos reader for a tree: the adapter's, which knows no tree, each repo it reads given the
tree's ID, and read in full where the tree manages it."""

from collections.abc import Mapping

from tests.support.repo import MARKS, TREE_ID, repo

from treepos.adapters.memory_github.repos import ReposReader
from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.github.repository.marks import PROPERTIES
from treepos.github.repository.model import Repo
from treepos.github.repository.provider import ProviderSettings
from treepos.pipeline.tree_repos import tree_repos

UNLISTED = ProviderSettings(delete_branch_on_merge=True)  # only the repo read alone holds it


def read() -> Mapping[str, Repo]:
    """The repos of acme, api the tree's and web nobody's, as the tree reads them."""
    github = MemoryGitHub(orgs=["acme"])
    repos = [repo("api", marks=MARKS, provider=UNLISTED), repo("web", provider=UNLISTED)]
    github.seed_repos("acme", repos)
    github.properties("acme").update(PROPERTIES)
    return tree_repos(lambda full: ReposReader(github, full), TREE_ID).read("acme")


def test_each_repo_read_is_given_the_trees_id() -> None:
    assert {at: each.read_by for at, each in read().items()} == {"api": TREE_ID, "web": TREE_ID}


def test_only_a_repo_the_tree_manages_is_read_in_full() -> None:
    settings = {at: each.provider.delete_branch_on_merge for at, each in read().items()}
    assert settings == {"api": True, "web": None}
