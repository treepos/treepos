"""`team`: a GitHub team's name, parent, privacy and members."""

from typing import Any

import pytest
from pydantic import ValidationError
from tests.support.stub_kinds import kinds
from tests.support.walk import built_codes, built_ok, written

from treepos.core.codes import Code
from treepos.framework.kind import Kind, Role
from treepos.framework.sets import READ_ONCE
from treepos.framework.spec import Spec
from treepos.kinds.team import TEAM
from treepos.kinds.team.spec import TeamSpec


class Group(Spec):  # a member source, standing in for the ones that ship
    group: str


GROUP = Kind(name="member_source/group", role=Role.VALUE, spec=Group)
KINDS = kinds(TEAM, GROUP)


def spec(**github: Any) -> TeamSpec:
    return TeamSpec.model_validate({"github": {"name": "devs"} | github})


def test_only_a_name_is_required_and_the_rest_default() -> None:
    team = spec()
    assert (team.github.name, team.github.parent, team.github.privacy, team.previously) == (
        "devs",
        None,
        None,  # GitHub's default: closed with a parent, else secret
        (),
    )


def test_its_members_default_to_a_list_with_nothing_written() -> None:
    team = built_ok(written("team", "devs", github={"name": "devs"}), KINDS)
    [members] = team.children
    assert (members.built.placed.definition.name, members.built.placed.spec) == (
        "member_source/list",
        Spec(),
    )


def test_its_members_are_read_from_the_member_source_it_names() -> None:
    members = written("member_source/group", group="platform")
    team = built_ok(written("team", "devs", github={"name": "devs", "members": members}), KINDS)
    assert team.children[0].built.placed.spec == Group(group="platform")


def test_a_team_with_a_parent_is_closed_as_github_nests_no_secret_team() -> None:
    with pytest.raises(ValidationError, match="a team with a parent is closed"):
        spec(parent="engineering", privacy="secret")
    assert spec(parent="engineering", privacy="closed").github.privacy == "closed"


@pytest.mark.parametrize(
    ("github", "problem"),
    [
        ({"name": ""}, "a team's name"),
        ({"privacy": "visible"}, "'secret' or 'closed'"),
    ],
)
def test_a_name_or_privacy_github_refuses_is_refused(github: dict[str, str], problem: str) -> None:
    with pytest.raises(ValidationError, match=problem):
        spec(**github)


def test_its_former_names_are_read_as_written_whatever_they_repeat() -> None:
    previously = ["Old Devs", "old  devs", "Devs"]
    written = TeamSpec.model_validate({"github": {"name": "devs"}, "previously": previously})
    assert written.previously == ("Old Devs", "old  devs", "Devs")


def test_a_team_is_never_its_own_parent() -> None:
    with pytest.raises(ValidationError, match="never its own parent"):
        spec(parent="Devs")


def test_its_members_are_a_member_source_and_nothing_else() -> None:
    members = written("revision/branch", name="main")
    team = written("team", "devs", github={"name": "devs", "members": members})
    assert built_codes(team, KINDS) == [("spec.github.members", Code.SCHEMA_INVALID)]


def test_a_former_name_written_again_exactly_is_read_once() -> None:
    written = {"github": {"name": "devs"}, "previously": ["Old", "Older", "Old"]}
    assert TeamSpec.model_validate(written, context=READ_ONCE).previously == ("Old", "Older")


def test_former_names_one_only_as_github_compares_them_are_kept_as_written() -> None:
    written = {"github": {"name": "devs"}, "previously": ["Old", "old"]}
    assert TeamSpec.model_validate(written).previously == ("Old", "old")
