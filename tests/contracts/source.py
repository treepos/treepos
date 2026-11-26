"""What every source keeps: reading a file by repo, revision and path."""

from collections.abc import Mapping

import pytest

from treepos.core.files import Branch, Commit, FileAt
from treepos.ports.source import Source, SourceError

MAIN = FileAt("org-tree", Branch("main"), ".treepos/base.yaml")
PINNED = FileAt("org-tree", Commit("3f9c2e1a4b5c6d7e8f9a0b1c2d3e4f5a6b7c8d9e"), MAIN.path)


class SourceContract:
    def make(self, files: Mapping[FileAt, str]) -> Source:
        """A source holding exactly these files."""
        raise NotImplementedError

    def test_a_file_reads_as_its_text(self) -> None:
        assert self.make({MAIN: "kind: organization\n"}).read(MAIN) == "kind: organization\n"

    def test_the_same_path_at_another_revision_is_another_file(self) -> None:
        source = self.make({MAIN: "a: 1\n", PINNED: "a: 2\n"})
        assert (source.read(MAIN), source.read(PINNED)) == ("a: 1\n", "a: 2\n")

    def test_an_empty_file_reads_as_empty_text(self) -> None:
        assert self.make({MAIN: ""}).read(MAIN) == ""

    @pytest.mark.parametrize(
        "missing",
        [
            FileAt("web", MAIN.revision, MAIN.path),
            FileAt(MAIN.repo, Branch("dev"), MAIN.path),
            FileAt(MAIN.repo, MAIN.revision, "other.yaml"),
        ],
        ids=["repo", "revision", "path"],
    )
    def test_anything_missing_is_an_error_never_an_empty_file(self, missing: FileAt) -> None:
        with pytest.raises(SourceError):
            self.make({MAIN: "a: 1\n"}).read(missing)
