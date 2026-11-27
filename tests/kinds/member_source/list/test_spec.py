"""`member_source/list` 0.1: the team's members, by handle, and handles excluded."""

import pytest
from pydantic import ValidationError

from treepos.kinds.member_source.list.spec import ListSpec


def test_members_and_exclusions_are_handles_and_both_default_empty() -> None:
    assert ListSpec.model_validate({}) == ListSpec(members=(), exclude=())
    listed = ListSpec.model_validate({"members": ["alice", "bob"], "exclude": ["bob"]})
    assert (listed.members, listed.exclude) == (("alice", "bob"), ("bob",))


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
