"""The in-memory GitHub's table: a reader and a writer for each object type the catalogue holds, and
no other, since a type with no reader would be no part of a snapshot, and nothing planned for it."""

from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.adapters.memory_github.tables import readers, writers
from treepos.catalogue import OBJECT_TYPES


def test_it_reads_and_writes_each_object_type_the_catalogue_holds_and_no_other() -> None:
    github = MemoryGitHub(orgs=["acme"])
    read = readers(github, full=lambda _: True)
    assert set(read) == set(OBJECT_TYPES) == set(writers(github))
