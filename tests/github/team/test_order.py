"""How a team's operations are ordered: a parent before its children, which are within it."""

from tests.support.repo import RUN

from treepos.github.team.model import Team
from treepos.github.team.operations import CreateTeam, DeleteTeam, UpdateTeam
from treepos.github.team.order import needs, provides, remove, within

ENG = Team(name="Engineering", privacy="closed", id=1)
DEVS = Team(name="devs", privacy="closed", parent="engineering", id=2)


def test_a_created_team_provides_its_slug_and_needs_its_parent() -> None:
    create = CreateTeam(DEVS)
    assert (provides(create), needs(create)) == ((("team", "devs"),), (("team", "engineering"),))


def test_a_renamed_team_provides_its_new_slug_and_a_moved_one_needs_its_parent() -> None:
    update = UpdateTeam("devs", changes={"name": "Developers", "parent": "platform"}, expect={})
    assert (provides(update), needs(update)) == ((("team", "developers"),), (("team", "platform"),))
    assert needs(UpdateTeam("devs", changes={"parent": None}, expect={})) == ()


def test_a_team_made_closed_provides_its_slug_as_github_puts_none_under_a_secret_one() -> None:
    closed, secret = (UpdateTeam("eng", {"privacy": p}, {}) for p in ("closed", "secret"))
    assert (provides(closed), provides(secret)) == ((("team", "eng"),), ())


def test_a_change_waits_for_the_parent_it_expects_as_a_parent_renamed_first_would_be() -> None:
    update = UpdateTeam("devs", changes={"parent": None}, expect={"parent": "engineering-org"})
    assert needs(update) == (("team", "engineering-org"),)


def test_a_team_nobody_declares_is_deleted_expecting_it_as_seen() -> None:
    assert remove((ENG,), RUN) == (
        DeleteTeam(
            "engineering",
            expect={"id": 1, "name": "Engineering", "privacy": "closed", "parent": None},
        ),
    )


def test_a_child_is_within_its_parent_so_is_deleted_with_it() -> None:
    assert (within(DEVS), within(ENG)) == ((("team", "engineering"),), ())
