"""A GitHub team's diff: the operations that make the live team match the desired one."""

from dataclasses import replace

from treepos.github.team.diff import diff, remove
from treepos.github.team.model import Team
from treepos.github.team.operations import CreateTeam, DeleteTeam, UpdateTeam

LIVE = Team(name="devs", privacy="closed", parent="engineering", id=7)
DESIRED = replace(LIVE, id=None)  # a desired team has no ID: GitHub gives it one


def test_a_team_github_doesnt_have_is_created_as_desired() -> None:
    assert diff(DESIRED, None) == (CreateTeam(DESIRED),)


def test_a_team_in_step_with_github_needs_nothing() -> None:
    assert diff(DESIRED, LIVE) == ()


def test_each_changed_setting_is_written_carrying_what_the_plan_saw() -> None:
    desired = replace(DESIRED, privacy="secret", parent=None)
    assert diff(desired, LIVE) == (
        UpdateTeam(
            "devs",
            changes={"privacy": "secret", "parent": None},
            expect={"id": 7, "privacy": "closed", "parent": "engineering"},
        ),
    )


def test_a_rename_updates_the_live_team_under_its_old_slug_keeping_its_id() -> None:
    renamed = replace(DESIRED, name="Developers")
    assert diff(renamed, LIVE) == (
        UpdateTeam("devs", changes={"name": "Developers"}, expect={"id": 7, "name": "devs"}),
    )


def test_a_change_of_case_alone_is_a_rename() -> None:
    [update] = diff(replace(DESIRED, name="Devs"), LIVE)
    assert update == UpdateTeam("devs", changes={"name": "Devs"}, expect={"id": 7, "name": "devs"})


def test_an_id_is_githubs_and_never_a_change() -> None:
    assert diff(replace(DESIRED, id=None), replace(LIVE, id=8)) == ()


def test_a_team_nobody_declares_is_deleted_by_slug_expecting_its_id() -> None:
    assert remove(LIVE) == DeleteTeam("devs", expect={"id": 7})


def test_a_teams_slug_is_derived_from_its_name() -> None:
    assert Team(name="Platform Security", privacy="secret").slug == "platform-security"
