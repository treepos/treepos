"""What every source keeps: reading a file by repo, revision and path."""

from collections.abc import Mapping

import pytest

from tests.support.github_data import SHA
from treepos.core.files import Branch, Commit, FileAt
from treepos.ports.source import NoRepo, NotAFile, Source, SourceError

MAIN = FileAt("acme/org-tree", Branch("main"), ".treepos/base.yaml")
PINNED = FileAt(MAIN.repo, Commit(SHA), MAIN.path)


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

    def test_a_repo_that_isnt_there_is_no_repo_naming_it(self) -> None:
        with pytest.raises(NoRepo) as error:
            self.make({MAIN: "a: 1\n"}).read(FileAt("acme/web", MAIN.revision, MAIN.path))
        assert error.value.repo == "acme/web"

    @pytest.mark.parametrize(
        "missing",
        [FileAt(MAIN.repo, Branch("dev"), MAIN.path), FileAt(MAIN.repo, MAIN.revision, "o.yaml")],
        ids=["revision", "path"],
    )
    def test_anything_else_missing_is_an_error_that_doesnt_blame_the_repo(
        self, missing: FileAt
    ) -> None:
        with pytest.raises(SourceError) as error:
            self.make({MAIN: "a: 1\n"}).read(missing)
        assert not isinstance(error.value, NoRepo)

    def test_a_folder_is_not_a_file(self) -> None:
        with pytest.raises(NotAFile):
            self.make({MAIN: "a: 1\n"}).read(FileAt(MAIN.repo, MAIN.revision, ".treepos"))

    def test_a_path_in_another_case_is_another_file_as_on_github(self) -> None:
        upper = FileAt(MAIN.repo, MAIN.revision, MAIN.path.upper())
        with pytest.raises(SourceError):
            self.make({MAIN: "a: 1\n"}).read(upper)

    @pytest.mark.parametrize(
        "path", ["", ".", "/etc/passwd", "../base.yaml", ".treepos\\base.yaml", ".treepos/"]
    )
    def test_what_isnt_a_path_to_a_file_in_the_repo_is_an_error(self, path: str) -> None:
        with pytest.raises(SourceError):
            self.make({MAIN: "a: 1\n"}).read(FileAt(MAIN.repo, MAIN.revision, path))
