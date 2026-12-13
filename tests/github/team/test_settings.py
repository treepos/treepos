"""A team's settings, its own and its provider's, and the team as a plan saw it."""

from treepos.github.team.model import Team
from treepos.github.team.settings import SETTINGS, as_seen


def test_a_teams_id_is_githubs_so_no_setting_config_sets() -> None:
    assert "id" not in SETTINGS


def test_a_team_as_seen_is_its_id_and_its_own_settings_even_none() -> None:
    team = Team("devs", "secret", id=7)
    assert as_seen(team) == {"id": 7, "name": "devs", "privacy": "secret", "parent": None}


def test_a_provider_setting_read_is_seen_even_empty_and_one_unread_isnt() -> None:
    seen = as_seen(Team("devs", "closed", id=7, description=""))
    assert seen["description"] == ""
    assert "notification_setting" not in seen
