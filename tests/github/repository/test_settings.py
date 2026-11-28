"""A repo as a plan saw it: its ID and every setting."""

from treepos.github.repository.marks import Marks
from treepos.github.repository.model import Repo
from treepos.github.repository.settings import as_seen


def test_a_repo_as_seen_is_its_id_and_settings_not_its_marks_or_whether_its_archived() -> None:
    repo = Repo("api", "public", ("config",), archived=True, id=9, marks=Marks("1", "1", "api"))
    assert as_seen(repo) == {"id": 9, "name": "api", "visibility": "public", "topics": ("config",)}
