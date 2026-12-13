"""A wanted team while another is under it: one that nests, as it's wanted otherwise."""

from dataclasses import replace

from treepos.github.team.as_parent import as_parent
from treepos.github.team.model import Team
from treepos.github.team.nesting import nests


def test_a_parent_nests_keeping_every_other_setting() -> None:
    team = Team("eng", "secret", description="Engineering")
    parent = as_parent(team)
    assert nests(parent.privacy)
    assert replace(parent, privacy=team.privacy) == team


def test_a_team_that_nests_already_is_as_it_was() -> None:
    team = Team("eng", "closed")
    assert as_parent(team) == team
