"""How a team's operations are ordered: a parent before its children, a parent deleted with them."""

from treepos.github.team.model import Team
from treepos.github.team.operations import CreateTeam, DeleteTeam, UpdateTeam
from treepos.github.team.order import needs, provides, remove

ENG = Team(name="Engineering", privacy="closed", id=1)
DEVS = Team(name="devs", privacy="closed", parent="engineering", id=2)


def test_a_created_team_provides_its_slug_and_needs_its_parent() -> None:
    create = CreateTeam(DEVS)
    assert (provides(create), needs(create)) == ((("team", "devs"),), (("team", "engineering"),))


def test_a_renamed_team_provides_its_new_slug_and_a_moved_one_needs_its_parent() -> None:
    update = UpdateTeam("devs", changes={"name": "Developers", "parent": "platform"}, expect={})
    assert (provides(update), needs(update)) == ((("team", "developers"),), (("team", "platform"),))
    assert needs(UpdateTeam("devs", changes={"parent": None}, expect={})) == ()


def test_a_change_waits_for_the_parent_it_expects_as_a_parent_renamed_first_would_be() -> None:
    update = UpdateTeam("devs", changes={"parent": None}, expect={"parent": "engineering-org"})
    assert needs(update) == (("team", "engineering-org"),)


def test_a_parent_removed_with_its_children_is_deleted_alone_as_github_deletes_them_too() -> None:
    other = Team(name="ops", privacy="secret", id=3)
    assert remove((DEVS, ENG, other)) == (
        DeleteTeam(
            "engineering",
            expect={"id": 1, "name": "Engineering", "privacy": "closed", "parent": None},
        ),
        DeleteTeam("ops", expect={"id": 3, "name": "ops", "privacy": "secret", "parent": None}),
    )
