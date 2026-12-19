"""A live team's access once the plan's renames have run."""

from treepos.github.team_access.follow import follow
from treepos.github.team_access.model import TeamAccess

ACCESS = TeamAccess("API", "devs", "write")


def test_it_follows_its_repos_rename_by_the_repos_address() -> None:
    assert follow(ACCESS, {"repository": {"api": "gateway"}}) == TeamAccess(
        "gateway", "devs", "write"
    )


def test_it_follows_its_teams_rename() -> None:
    assert follow(ACCESS, {"team": {"devs": "engineers"}}) == TeamAccess(
        "API", "engineers", "write"
    )


def test_it_stays_where_nothing_it_is_on_is_renamed() -> None:
    assert follow(ACCESS, {"repository": {"web": "site"}, "team": {"ops": "sre"}}) == ACCESS
