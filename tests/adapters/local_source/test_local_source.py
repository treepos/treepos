"""A repo read from a local folder, against the source contract, and never through a link."""

import os
import subprocess
from collections.abc import Mapping
from pathlib import Path

import pytest
from tests.contracts.source import MAIN, SourceContract

from treepos.adapters.local_source import LocalSource
from treepos.core.files import FileAt, Revision
from treepos.ports.source import NotAFile, Source, SourceError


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


def test_a_folder_missing_from_disk_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(SourceError, match="doesn't exist"):
        source(tmp_path / "gone").read(MAIN)


@pytest.mark.parametrize(
    "target",
    ["real.yaml", "../outside.yaml", "nothing.yaml", ".treepos/base.yaml"],
    ids=["inside", "outside", "dangling", "loop"],
)
def test_a_file_read_through_a_symlink_is_refused_wherever_it_points(
    tmp_path: Path, target: str
) -> None:
    repo = tmp_path / "repo"
    write(repo / "real.yaml", "a: 1\n")
    write(tmp_path / "outside.yaml", "a: 1\n")
    symlink(repo / MAIN.path, repo / target)
    with pytest.raises(NotAFile, match="read through a symlink or junction"):
        source(repo).read(MAIN)


def test_a_folder_on_the_path_that_is_a_symlink_is_refused(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    write(repo / "shared" / "base.yaml", "a: 1\n")
    symlink(repo / ".treepos", repo / "shared")
    with pytest.raises(SourceError, match="symlink"):
        source(repo).read(MAIN)


def test_the_folder_itself_reached_through_a_symlink_is_followed(tmp_path: Path) -> None:
    write(tmp_path / "repo" / MAIN.path, "a: 1\n")
    symlink(tmp_path / "link", tmp_path / "repo")
    assert source(tmp_path / "link").read(MAIN) == "a: 1\n"


@pytest.mark.skipif(os.name != "nt", reason="junctions are Windows'")
def test_a_folder_on_the_path_that_is_a_windows_junction_is_refused(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    write(repo / "shared" / "base.yaml", "a: 1" + chr(10))
    link, target = repo / ".treepos", repo / "shared"
    subprocess.run(
        ["cmd", "/c", "mklink", "/J", str(link), str(target)], check=True, capture_output=True
    )
    with pytest.raises(SourceError, match="symlink"):
        source(repo).read(MAIN)
