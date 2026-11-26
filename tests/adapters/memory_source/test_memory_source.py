"""The source held in memory."""

import pytest

from treepos.adapters.memory_source import MemorySource
from treepos.core.files import Branch, Commit, FileAt
from treepos.ports.source import SourceError

SOURCE = MemorySource({"org-tree": {Branch("main"): {"base.yaml": "a: 1\n"}}})


def test_a_file_is_read_by_repo_revision_and_path() -> None:
    assert SOURCE.read(FileAt("org-tree", Branch("main"), "base.yaml")) == "a: 1\n"


@pytest.mark.parametrize(
    ("at", "problem"),
    [
        (FileAt("web", Branch("main"), "base.yaml"), "no repo web"),
        (FileAt("org-tree", Commit("abc"), "base.yaml"), "has no"),
        (FileAt("org-tree", Branch("main"), "other.yaml"), "doesn't exist"),
    ],
)
def test_anything_missing_is_an_error_never_an_empty_file(at: FileAt, problem: str) -> None:
    with pytest.raises(SourceError, match=problem):
        SOURCE.read(at)
