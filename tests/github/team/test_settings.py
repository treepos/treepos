"""A team's settings, the ones config sets."""

from treepos.github.team.settings import SETTINGS


def test_a_teams_id_is_githubs_so_no_setting_config_sets() -> None:
    assert "id" not in SETTINGS
