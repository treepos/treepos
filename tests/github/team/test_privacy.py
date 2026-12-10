"""The privacy GitHub gives a team that doesn't name one: secret, or closed under a parent."""

from treepos.github.team.privacy import privacy


def test_a_team_written_with_a_privacy_has_it() -> None:
    assert privacy("closed", parent=None) == "closed"
    assert privacy("secret", parent=None) == "secret"


def test_a_team_without_one_is_secret_alone_and_closed_under_a_parent() -> None:
    assert privacy(None, parent=None) == "secret"
    assert privacy(None, parent="eng") == "closed"
