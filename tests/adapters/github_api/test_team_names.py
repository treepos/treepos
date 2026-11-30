"""An org's teams as treepos knows them, by the slug it derives from each name, and two it would
know as one refused."""

import pytest

from treepos.adapters.github_api.api import TeamData
from treepos.adapters.github_api.team_names import TeamsClash, by_name


def team(id: int, name: str, slug: str) -> TeamData:
    return TeamData(id, name, slug, "closed", None)


def test_each_team_is_known_by_its_names_slug_keeping_the_slug_github_gave_it() -> None:
    engineering = team(1, "Engineering", "engineering-1")  # GitHub's slug isn't the name's
    found = by_name([engineering, team(2, "Platform Eng", "platform-eng")])
    assert set(found) == {"engineering", "platform-eng"}
    assert found["engineering"].slug == "engineering-1"


def test_two_teams_whose_names_give_one_slug_are_a_clash_naming_both() -> None:
    with pytest.raises(
        TeamsClash, match="teams Platform Eng and platform eng are both platform-eng"
    ):
        by_name(
            [team(1, "Platform Eng", "platform-eng"), team(2, "platform eng", "platform-eng-1")]
        )


def test_no_teams_are_known_as_none() -> None:
    assert by_name([]) == {}
