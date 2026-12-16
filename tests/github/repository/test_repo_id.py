"""The repos a writer made, whose IDs the values that name them take."""

import pytest

from treepos.github.repository.repo_id import RepoId, UnmadeRepo, resolved


def test_values_are_written_as_they_are_but_a_repo_made_here_by_its_id() -> None:
    values = {"owner": RepoId("Data"), "handle": "web"}
    assert resolved(values, {"data": 7}) == {"owner": "7", "handle": "web"}


def test_a_repo_named_by_its_id_already_is_written_by_it() -> None:
    assert resolved({"owner": RepoId("data", 9)}, {}) == {"owner": "9"}


def test_a_repo_the_writer_didnt_make_is_refused() -> None:
    with pytest.raises(UnmadeRepo, match="repo data wasn't made by this run"):
        resolved({"owner": RepoId("data")}, {"web": 7})
