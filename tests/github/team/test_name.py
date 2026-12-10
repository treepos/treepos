"""A team's name, as GitHub takes one."""

import pytest
from pydantic import TypeAdapter, ValidationError

from treepos.github.team.name import TeamName

NAME = TypeAdapter[str](TeamName)


@pytest.mark.parametrize("name", ["devs", "Old Devs", "x" * 255])
def test_a_name_with_a_slug_at_most_255_long_is_a_teams_name(name: str) -> None:
    assert NAME.validate_python(name) == name


@pytest.mark.parametrize(
    "name",
    ["", "   ", "チーム", "x" * 256],
    ids=["empty", "blank", "no slug", "too long"],
)
def test_anything_else_isnt_a_teams_name(name: str) -> None:
    with pytest.raises(ValidationError, match="isn't a team's name"):
        NAME.validate_python(name)
