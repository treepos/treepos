"""What a rule matches, and what its `exclude` takes back out, by kind, handle, key and version."""

from typing import Any

import pytest
from pydantic import ValidationError

from treepos.kinds.policy.match import Exclude, Match


def test_each_field_takes_one_value_or_a_list_of_them() -> None:
    match = Match.model_validate(
        {"kind": ["repository", "team"], "handle": "platform-*", "version": "0.1.*", "depth": 0}
    )
    assert (match.kind, match.handle, match.version, match.depth) == (
        ("repository", "team"),
        ("platform-*",),
        ("0.1.*",),
        0,
    )
    assert Match.model_validate({"kind": "branch_rule", "key": ["main", "release/*"]}).key == (
        "main",
        "release/*",
    )


def test_a_match_names_its_kinds_and_an_exclude_needs_none() -> None:
    with pytest.raises(ValidationError, match="kind"):
        Match.model_validate({"handle": "api"})
    assert Exclude.model_validate({"handle": "api"}).kind is None


REFUSED: list[tuple[dict[str, Any], str]] = [
    ({"kind": "member_*"}, "isn't a kind pattern"),
    ({"kind": "team", "handle": "*-api"}, "isn't a name pattern"),
    ({"kind": "team", "version": "0.*.1"}, "isn't a version pattern"),
    ({"kind": "team", "depth": -1}, "greater than or equal to 0"),
    ({"kind": "team", "depth": True}, "depth"),
    ({"kind": "branch_rule", "key": ""}, "at least 1 character"),
]


@pytest.mark.parametrize(
    ("fields", "says"),
    REFUSED,
    ids=["kind", "handle", "version", "depth below 0", "depth as a boolean", "an empty key"],
)
def test_a_pattern_or_depth_research_refuses_is_refused(fields: dict[str, Any], says: str) -> None:
    with pytest.raises(ValidationError, match=says):
        Match.model_validate(fields)
