"""A live ruleset follows its repo's rename, as GitHub keeps it in the repo by ID."""

from treepos.github.ruleset.follow import follow
from treepos.github.ruleset.model import Ruleset

LIVE = Ruleset("API", "treepos branch: main", id=7)


def test_it_moves_with_its_renamed_repo_whatever_the_case() -> None:
    assert follow(LIVE, {"repository": {"api": "web"}}).repo == "web"


def test_it_stays_where_its_repo_isnt_renamed() -> None:
    assert follow(LIVE, {"repository": {"docs": "web"}}) == LIVE
