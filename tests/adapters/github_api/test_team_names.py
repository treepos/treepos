"""An org's teams as treepos knows them, by the slug it derives from each name, and two it would
know as one refused."""

import pytest
from tests.support.github_data import team_data

from treepos.adapters.github_api.team_names import TeamsClash, by_name


def test_each_team_is_known_by_its_names_slug_keeping_the_slug_github_gave_it() -> None:
    engineering = team_data("engineering-1", name="Engineering")  # GitHub's slug isn't the name's
    found = by_name([engineering, team_data("platform-eng", id=2, name="Platform Eng")])
    assert set(found) == {"engineering", "platform-eng"}
    assert found["engineering"].slug == "engineering-1"


def test_two_teams_whose_names_give_one_slug_are_a_clash_naming_both() -> None:
    with pytest.raises(
        TeamsClash, match="teams Platform Eng and platform eng are both platform-eng"
    ):
        by_name(
            [
                team_data("platform-eng", name="Platform Eng"),
                team_data("platform-eng-1", id=2, name="platform eng"),
            ]
        )


def test_no_teams_are_known_as_none() -> None:
    assert by_name([]) == {}
