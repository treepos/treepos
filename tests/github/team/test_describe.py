"""A team's operations as the plan format writes them: what, on which team, expecting what."""

import pytest

from treepos.github.team.describe import describe
from treepos.github.team.model import Team
from treepos.github.team.operations import CreateTeam, DeleteTeam, UpdateTeam


def test_a_create_names_the_org_and_the_team_and_expects_it_absent() -> None:
    described = describe(CreateTeam(Team(name="devs", privacy="closed", parent="eng")), "acme")
    assert described.op == "create"
    assert described.target == {"kind": "team", "org": "acme", "name": "devs"}
    assert described.preconditions == {"absent": True}
    assert described.changes == {"privacy": "closed", "parent": "eng"}


def test_an_update_names_the_team_by_id_and_expects_the_live_values_it_read() -> None:
    update = UpdateTeam(
        "devs", changes={"privacy": "secret"}, expect={"id": 7, "privacy": "closed"}
    )
    described = describe(update, "acme")
    assert described.op == "update"
    assert described.target == {"kind": "team", "team_id": 7, "slug": "devs"}
    assert (described.preconditions, described.changes) == (
        {"privacy": "closed"},
        {"privacy": "secret"},
    )


def test_a_delete_names_the_team_by_id_and_expects_it_as_its_plan_saw_it() -> None:
    expect = {"id": 7, "name": "devs", "privacy": "closed", "parent": None}
    described = describe(DeleteTeam("devs", expect=expect), "acme")
    assert (described.op, described.target) == (
        "delete",
        {"kind": "team", "team_id": 7, "slug": "devs"},
    )
    assert described.preconditions == {"name": "devs", "privacy": "closed", "parent": None}
    assert described.changes == {}


def test_a_change_to_a_live_team_with_no_id_is_a_bug_in_the_type_and_says_so() -> None:
    with pytest.raises(TypeError, match="team devs"):
        describe(DeleteTeam("devs", expect={}), "acme")
