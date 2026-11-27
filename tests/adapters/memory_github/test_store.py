"""Seeding the in-memory GitHub, which keeps GitHub's rules even for a test's starting state."""

import pytest

from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.github.team.model import Team


@pytest.mark.parametrize(
    ("teams", "problem"),
    [
        ([Team(name="X", privacy="secret"), Team(name="x", privacy="secret")], "slug x"),
        ([Team(name="devs", privacy="closed", parent="engineering")], "no parent team engineering"),
    ],
    ids=["a slug twice", "a missing parent"],
)
def test_a_starting_state_github_couldnt_hold_is_refused(teams: list[Team], problem: str) -> None:
    with pytest.raises(ValueError, match=problem):
        MemoryGitHub(orgs=["acme"]).seed_teams("acme", teams)
