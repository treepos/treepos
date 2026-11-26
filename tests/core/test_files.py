"""Where a file is, and paths relative to it."""

import posixpath

import pytest
from hypothesis import given
from hypothesis import strategies as st

from treepos.core.files import Branch, Commit, FileAt, PathError, relative_path, repo_path

BASE = FileAt("org-tree", Branch("main"), ".treepos/base.yaml")


def test_a_relative_path_is_read_from_the_files_folder_in_the_same_repo_and_revision() -> None:
    assert BASE.beside("./repos/docs.yaml") == FileAt(
        "org-tree", Branch("main"), ".treepos/repos/docs.yaml"
    )
    assert BASE.beside("../README.md").path == "README.md"


@pytest.mark.parametrize("path", ["../../x.yaml", "/etc/passwd", r"a\b.yaml", "a/.."])
def test_a_path_out_of_the_repo_or_absolute_is_refused(path: str) -> None:
    with pytest.raises(PathError):
        BASE.beside(path)


@pytest.mark.parametrize("path", ["", ".", "repos/", "a/.."])
def test_a_path_to_a_file_never_names_a_folder(path: str) -> None:
    with pytest.raises(PathError):
        relative_path(path)


def test_a_repo_path_is_normalised() -> None:
    assert repo_path("./a/../b/c.yaml") == "b/c.yaml"


def test_a_file_reads_as_repo_revision_and_path() -> None:
    assert str(BASE) == "org-tree@main:.treepos/base.yaml"
    assert str(FileAt("web", Commit("3f9c2e1a4b"), "a.yaml")) == "web@3f9c2e1:a.yaml"


_SEGMENTS = st.lists(st.sampled_from(["a", "b", "..", ".", "c.yaml", ""]), min_size=1, max_size=8)


@given(_SEGMENTS)
def test_a_path_beside_a_file_is_read_in_its_repo_or_refused_exactly_when_it_cant_be(
    segments: list[str],
) -> None:
    path = "/".join(segments)
    joined = posixpath.normpath(posixpath.join(posixpath.dirname(BASE.path), path))
    refused = (
        not path
        or path.startswith("/")
        or path.endswith("/")
        or posixpath.normpath(path) == "."
        or joined in (".", "..")  # the repo's root is a folder
        or joined.startswith("../")
    )
    if refused:
        with pytest.raises(PathError):
            BASE.beside(path)
    else:
        assert BASE.beside(path) == FileAt(BASE.repo, BASE.revision, joined)
