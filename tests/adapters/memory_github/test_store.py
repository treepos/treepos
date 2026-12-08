"""Seeding the in-memory GitHub, which keeps GitHub's rules even for a test's starting state."""

import pytest

from treepos.adapters.memory_github.store import NEW_ORG, MemoryGitHub
from treepos.github.organization.settings import SETTINGS
from treepos.github.team.model import Team


@pytest.mark.parametrize(
    ("teams", "problem"),
    [
        ([Team(name="X", privacy="secret"), Team(name="x", privacy="secret")], "slug x"),
        ([Team(name="devs", privacy="closed", parent="engineering")], "no parent team engineering"),
        ([Team("eng", "secret"), Team("devs", "closed", parent="eng")], "neither can be secret"),
        ([Team("eng", "closed"), Team("devs", "secret", parent="eng")], "neither can be secret"),
    ],
    ids=["a slug twice", "a missing parent", "a secret parent", "a secret child"],
)
def test_a_starting_state_github_couldnt_hold_is_refused(teams: list[Team], problem: str) -> None:
    with pytest.raises(ValueError, match=problem):
        MemoryGitHub(orgs=["acme"]).seed_teams("acme", teams)


def test_a_new_org_has_every_setting_an_org_has() -> None:
    assert set(NEW_ORG) == set(SETTINGS)


def test_a_new_org_has_repository_projects_on_as_github_gives_one() -> None:
    assert NEW_ORG["has_repository_projects"] is True
