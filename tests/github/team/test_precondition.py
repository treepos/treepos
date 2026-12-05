"""A team operation's precondition, re-checked against live teams before apply writes it."""

from treepos.github.team.model import Team
from treepos.github.team.operations import CreateTeam, DeleteTeam, UpdateTeam
from treepos.github.team.precondition import unmet

DEVS = Team(name="devs", privacy="closed", id=7)
LIVE = {"devs": DEVS}


def test_a_create_needs_its_slug_free() -> None:
    assert unmet(CreateTeam(Team(name="ops", privacy="closed")), LIVE) is None
    assert unmet(CreateTeam(Team(name="Devs", privacy="secret")), LIVE) == (
        "a team already has the slug devs"
    )


def test_a_change_needs_the_team_as_its_plan_saw_it() -> None:
    update = UpdateTeam(
        "devs", changes={"privacy": "secret"}, expect={"id": 7, "privacy": "closed"}
    )
    assert unmet(update, LIVE) is None


def test_a_change_to_a_team_since_changed_is_unmet_saying_what_changed() -> None:
    update = UpdateTeam("devs", changes={"name": "x"}, expect={"id": 7, "privacy": "secret"})
    assert unmet(update, LIVE) == "devs's privacy is closed now, not secret"


def test_a_team_deleted_and_made_again_under_the_slug_is_another_team() -> None:
    delete = DeleteTeam("devs", expect={"id": 8, "name": "devs"})
    assert "id is 7 now, not 8" in (unmet(delete, LIVE) or "")


def test_a_change_to_a_team_gone_since_is_unmet() -> None:
    assert unmet(DeleteTeam("ops", expect={"id": 9}), LIVE) == "there's no team ops now"
