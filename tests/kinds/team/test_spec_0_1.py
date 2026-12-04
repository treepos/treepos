"""`team` 0.1: a GitHub team's name, parent, privacy and members."""

from typing import Any

import pytest
from pydantic import ValidationError
from tests.support.walk import built, written

from treepos.kinds.team.spec_0_1 import TeamSpec0_1


def spec(**github: Any) -> TeamSpec0_1:
    return TeamSpec0_1.model_validate({"github": {"name": "devs"} | github})


def test_only_a_name_is_required_and_the_rest_default() -> None:
    team = spec()
    assert (team.github.name, team.github.parent, team.github.privacy, team.previously) == (
        "devs",
        None,
        None,  # GitHub's default: closed with a parent or a child, else secret
        (),
    )


def test_its_members_default_to_an_empty_list() -> None:
    team, findings = built(written("team", "devs", github={"name": "devs"}))
    assert findings == []
    assert team is not None
    [members] = team.children
    assert members.built.placed.definition.name == "member_source/list"
    assert members.built.placed.spec.members == ()


def test_its_members_are_read_from_the_member_source_it_names() -> None:
    members = written("member_source/list", exclude=["alice"])
    team, findings = built(written("team", "devs", github={"name": "devs", "members": members}))
    assert findings == []
    assert team is not None
    assert team.children[0].built.placed.spec.exclude == ("alice",)


def test_a_team_with_a_parent_is_closed_as_github_nests_no_secret_team() -> None:
    with pytest.raises(ValidationError, match="a team with a parent is closed"):
        spec(parent="engineering", privacy="secret")
    assert spec(parent="engineering", privacy="closed").github.privacy == "closed"


@pytest.mark.parametrize(
    ("github", "problem"),
    [
        ({"name": ""}, "a team's name"),
        ({"name": "   "}, "a team's name"),
        ({"name": "チーム"}, "a team's name"),  # it would have no slug
        ({"name": "x" * 256}, "a team's name"),  # 255 is reported, not documented
        ({"privacy": "visible"}, "'secret' or 'closed'"),
    ],
)
def test_a_name_or_privacy_github_refuses_is_refused(github: dict[str, str], problem: str) -> None:
    with pytest.raises(ValidationError, match=problem):
        spec(**github)


@pytest.mark.parametrize(
    "previously",
    [["old", "old"], ["Old Devs", "old  devs"]],
    ids=["the same name", "names GitHub reads as one"],
)
def test_its_former_names_are_each_written_once_compared_as_github_does(
    previously: list[str],
) -> None:
    with pytest.raises(ValidationError, match="is written twice"):
        TeamSpec0_1.model_validate({"github": {"name": "devs"}, "previously": previously})


def test_its_current_name_isnt_one_of_its_former_names() -> None:
    with pytest.raises(ValidationError, match="'Devs' is its name now"):
        TeamSpec0_1.model_validate({"github": {"name": "devs"}, "previously": ["Devs"]})


def test_a_team_is_never_its_own_parent() -> None:
    with pytest.raises(ValidationError, match="never its own parent"):
        spec(parent="Devs")


def test_its_members_are_a_member_source_and_nothing_else() -> None:
    members = written("revision/branch", name="main")
    _, findings = built(written("team", "devs", github={"name": "devs", "members": members}))
    assert findings == ["spec.github.members: this field holds member_source, not revision/branch"]
