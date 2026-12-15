"""The in-memory GitHub's table: a reader and a writer for each object type the catalogue holds, and
no other, since a type with no reader would be no part of a snapshot, and nothing planned for it.
Its repos reader reads in full only the repos it's told the tree manages."""

from collections.abc import Mapping

from tests.support.github_data import string_properties
from tests.support.repo import VALUES, repo

from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.adapters.memory_github.tables import readers, writers
from treepos.catalogue import OBJECT_TYPES
from treepos.github.repository.model import Repo
from treepos.github.repository.provider import ProviderSettings
from treepos.github.type_names import REPOSITORY

UNLISTED = ProviderSettings(delete_branch_on_merge=True)  # only the repo read alone holds it


def managed(type_name: str, live: object) -> bool:
    """Whether a live object is the repo `api`, the one the tree manages here."""
    return type_name == REPOSITORY and isinstance(live, Repo) and live.name == "api"


def test_it_reads_and_writes_each_object_type_the_catalogue_holds_and_no_other() -> None:
    github = MemoryGitHub(orgs=["acme"])
    read = readers(github, managed=managed)
    assert set(read) == set(OBJECT_TYPES) == set(writers(github))


def test_only_a_repo_the_tree_manages_is_read_in_full() -> None:
    github = MemoryGitHub(orgs=["acme"])
    repos = [repo("api", properties=VALUES, provider=UNLISTED), repo("web", provider=UNLISTED)]
    github.seed_repos("acme", repos)
    github.properties("acme").update(string_properties(*VALUES))
    read: Mapping[str, Repo] = readers(github, managed=managed)[REPOSITORY].read("acme")
    settings = {at: each.provider.delete_branch_on_merge for at, each in read.items()}
    assert settings == {"api": True, "web": None}
