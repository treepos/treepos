"""A repo as a plan saw it: its ID and every setting."""

from tests.support.repo import MARKS, repo

from treepos.github.repository.settings import as_seen


def test_a_repo_as_seen_is_its_id_and_settings_not_its_marks_or_whether_its_archived() -> None:
    live = repo(visibility="public", topics=("config",), archived=True, id=9, marks=MARKS)
    assert as_seen(live) == {"id": 9, "name": "api", "visibility": "public", "topics": ("config",)}
