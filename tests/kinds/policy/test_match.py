"""What a rule matches, and what its `exclude` takes back out, by kind, handle and depth."""

from typing import Any

import pytest
from pydantic import ValidationError

from treepos.framework.sets import READ_ONCE
from treepos.kinds.policy.match import Exclude, Match


def test_each_field_takes_one_value_or_a_list_of_them() -> None:
    match = Match.model_validate(
        {"kind": ["repository", "team"], "handle": "platform-*", "depth": 0}
    )
    assert (match.kind, match.handle, match.depth) == (("repository", "team"), ("platform-*",), 0)


def test_a_match_names_its_kinds_and_an_exclude_needs_none() -> None:
    with pytest.raises(ValidationError, match="kind"):
        Match.model_validate({"handle": "api"})
    assert Exclude.model_validate({"handle": "api"}).kind is None


REFUSED: list[tuple[dict[str, Any], str]] = [
    ({"kind": "member_*"}, "isn't a kind pattern"),
    ({"kind": "team", "handle": "*-api"}, "isn't a name pattern"),
    ({"kind": "team", "depth": -1}, "greater than or equal to 0"),
    ({"kind": "team", "depth": True}, "depth"),
]


@pytest.mark.parametrize(
    ("fields", "says"),
    REFUSED,
    ids=["kind", "handle", "depth below 0", "depth as a boolean"],
)
def test_a_pattern_or_depth_research_refuses_is_refused(fields: dict[str, Any], says: str) -> None:
    with pytest.raises(ValidationError, match=says):
        Match.model_validate(fields)


def test_neither_a_match_nor_an_exclude_takes_a_key_while_nothing_has_one() -> None:
    with pytest.raises(ValidationError, match=r"key\n  Extra inputs are not permitted"):
        Match.model_validate({"kind": "team", "key": "main"})
    with pytest.raises(ValidationError, match=r"key\n  Extra inputs are not permitted"):
        Exclude.model_validate({"key": "main"})


def test_its_kinds_and_handles_are_each_held_once() -> None:
    written = {"kind": ["team", "team"], "handle": ["o*", "o*"]}
    read = Match.model_validate(written, context=READ_ONCE)
    assert (read.kind, read.handle) == (("team",), ("o*",))
    assert Exclude.model_validate({"kind": "team"}, context=READ_ONCE).kind == ("team",)
