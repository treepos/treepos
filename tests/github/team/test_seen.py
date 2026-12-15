"""A team as a plan saw it: its ID, its own settings and each provider setting read."""

from treepos.github.team.model import Team
from treepos.github.team.seen import as_seen


def test_a_team_as_seen_is_its_id_and_its_own_settings_even_none() -> None:
    team = Team("devs", "secret", id=7)
    assert as_seen(team) == {"id": 7, "name": "devs", "privacy": "secret", "parent": None}


def test_a_provider_setting_read_is_seen_even_empty_and_one_unread_isnt() -> None:
    seen = as_seen(Team("devs", "closed", id=7, description=""))
    assert seen["description"] == ""
    assert "notification_setting" not in seen
