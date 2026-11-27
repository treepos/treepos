"""A live team as GitHub will have it once the plan's renames have run: under its parent still."""

from treepos.github.team.follow import follow
from treepos.github.team.model import Team


def test_a_team_follows_its_parents_rename() -> None:
    devs = Team(name="devs", privacy="closed", parent="eng", id=2)
    assert follow(devs, {"team": {"eng": "engineering"}}).parent == "engineering"


def test_a_team_whose_parent_isnt_renamed_is_as_it_was() -> None:
    top = Team(name="eng", privacy="closed", id=1)
    devs = Team(name="devs", privacy="closed", parent="eng", id=2)
    assert (
        follow(top, {"team": {"eng": "engineering"}}),
        follow(devs, {"team": {"ops": "o"}}),
    ) == (top, devs)
