"""`member_source/list` 0.1: the team's members, by handle, and handles excluded."""

import pytest
from pydantic import ValidationError

from treepos.kinds.member_source.list.spec import ListSpec


def test_members_and_exclusions_default_empty() -> None:
    assert ListSpec.model_validate({}) == ListSpec(members=(), exclude=())
    assert ListSpec.model_validate({"exclude": ["bob"]}).exclude == ("bob",)


def test_members_written_wait_for_the_people_registry() -> None:
    # A plan couldn't add them before handles resolve to accounts, so it says so.
    with pytest.raises(ValidationError, match="members need the people registry"):
        ListSpec.model_validate({"members": ["alice"]})


@pytest.mark.parametrize(
    ("spec", "problem"),
    [
        ({"members": ["alice", "alice"]}, "'alice' is written twice"),
        ({"exclude": ["Alice"]}, "isn't a handle"),
        ({"members": ["alice@example.com"]}, "isn't a handle"),
    ],
)
def test_members_are_a_set_of_handles(spec: dict[str, list[str]], problem: str) -> None:
    with pytest.raises(ValidationError, match=problem):
        ListSpec.model_validate(spec)
