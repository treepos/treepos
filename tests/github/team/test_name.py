"""A team's name, as GitHub takes one."""

import pytest
from pydantic import TypeAdapter, ValidationError

from treepos.github.team.name import TeamName

NAME = TypeAdapter[str](TeamName)


@pytest.mark.parametrize(
    "name",
    ["devs", "Old Devs", "!!!", "チーム", "x" * 255],
    ids=["a slug", "words", "only punctuation", "no latin letters", "the longest"],
)
def test_any_text_that_isnt_blank_at_most_255_long_is_a_teams_name(name: str) -> None:
    assert NAME.validate_python(name) == name


@pytest.mark.parametrize("name", ["", "   ", "x" * 256], ids=["empty", "blank", "too long"])
def test_anything_else_isnt_a_teams_name(name: str) -> None:
    with pytest.raises(ValidationError, match="isn't a team's name"):
        NAME.validate_python(name)
