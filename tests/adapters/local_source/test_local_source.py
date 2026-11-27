"""A repo read from a local folder, against the source contract, and kept inside its folder."""

from collections.abc import Mapping
from pathlib import Path

import pytest
from tests.contracts.source import MAIN, SourceContract

from treepos.adapters.local_source import LocalSource
from treepos.core.files import FileAt, Revision
from treepos.ports.source import Source, SourceError


class TestLocalSource(SourceContract):
    @pytest.fixture(autouse=True)
    def _disk(self, tmp_path: Path) -> None:
        self.disk = tmp_path

    def make(self, files: Mapping[FileAt, str]) -> Source:
        folders: dict[tuple[str, Revision], Path] = {}
        for at, text in files.items():
            folder = folders.setdefault((at.repo, at.revision), self.disk / str(len(folders)))
            write(folder / at.path, text)
        return LocalSource(folders)


def write(path: Path, text: str | bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(text, bytes):
        path.write_bytes(text)
    else:
        path.write_text(text, encoding="utf-8", newline="")


def symlink(link: Path, target: Path) -> None:
    link.parent.mkdir(parents=True, exist_ok=True)
    try:
        link.symlink_to(target)
    except OSError as error:  # Windows makes one only with developer mode or admin rights
        pytest.skip(f"this system can't make a symlink: {error}")


def source(folder: Path) -> LocalSource:
    return LocalSource({(MAIN.repo, MAIN.revision): folder})


def test_a_file_reads_as_written_uncommitted_changes_and_line_endings_alike(tmp_path: Path) -> None:
    write(tmp_path / MAIN.path, "a: 1\r\n")
    assert source(tmp_path).read(MAIN) == "a: 1\r\n"


def test_a_folder_isnt_a_file(tmp_path: Path) -> None:
    (tmp_path / MAIN.path).mkdir(parents=True)
    with pytest.raises(SourceError, match="isn't a file"):
        source(tmp_path).read(MAIN)


def test_a_file_that_isnt_utf8_is_an_error(tmp_path: Path) -> None:
    write(tmp_path / MAIN.path, b"\xff\xfe")
    with pytest.raises(SourceError, match="UTF-8"):
        source(tmp_path).read(MAIN)


def test_a_symlink_out_of_the_folder_is_refused(tmp_path: Path) -> None:
    write(tmp_path / "outside.yaml", "a: 1\n")
    repo = tmp_path / "repo"
    symlink(repo / MAIN.path, tmp_path / "outside.yaml")
    with pytest.raises(SourceError, match="outside"):
        source(repo).read(MAIN)


def test_a_symlink_within_the_folder_is_followed(tmp_path: Path) -> None:
    write(tmp_path / "real.yaml", "a: 1\n")
    symlink(tmp_path / MAIN.path, tmp_path / "real.yaml")
    assert source(tmp_path).read(MAIN) == "a: 1\n"


def test_a_folder_missing_from_disk_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(SourceError, match="doesn't exist"):
        source(tmp_path / "gone").read(MAIN)


def test_a_symlinked_folder_leading_out_is_refused(tmp_path: Path) -> None:
    write(tmp_path / "outside" / "base.yaml", "a: 1\n")
    repo = tmp_path / "repo"
    repo.mkdir()
    symlink(repo / ".treepos", tmp_path / "outside")
    with pytest.raises(SourceError, match="outside"):
        source(repo).read(MAIN)


def test_a_dangling_symlink_doesnt_exist(tmp_path: Path) -> None:
    symlink(tmp_path / MAIN.path, tmp_path / "nothing.yaml")
    with pytest.raises(SourceError, match="doesn't exist"):
        source(tmp_path).read(MAIN)


def test_a_symlink_loop_is_an_error_not_a_crash(tmp_path: Path) -> None:
    symlink(tmp_path / MAIN.path, tmp_path / MAIN.path)
    with pytest.raises(SourceError):
        source(tmp_path).read(MAIN)
