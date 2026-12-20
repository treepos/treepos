"""Kind patterns: a name split into segments, with `*` only as a whole last one."""

import pytest
from pydantic import TypeAdapter, ValidationError

from treepos.kinds.policy.patterns.segments import KindPatternText, kind_pattern


@pytest.mark.parametrize(
    ("pattern", "kind", "matches"),
    [
        ("repository", "repository", True),
        ("repository", "repository_config", False),
        ("member_source/*", "member_source/list", True),
        ("member_source/*", "member_source", False),
        ("member_source/*", "member_sources/list", False),
        ("member_source/*", "a/list", False),
        ("member_source/list", "member_source", False),
        ("a/#", "a/b", False),  # any last segment but a whole * is fixed
        ("*", "repository", True),
        ("*", "secret_source/sops", True),
    ],
)
def test_a_kind_pattern_matches_a_kind_or_every_implementation(
    pattern: str, kind: str, matches: bool
) -> None:
    assert kind_pattern(pattern).matches(kind) is matches


@pytest.mark.parametrize("pattern", ["member_*", "member_source/li*", "a/!*", "*/list", "a//b", ""])
def test_a_kind_pattern_with_a_star_anywhere_but_a_whole_last_segment_is_refused(
    pattern: str,
) -> None:
    with pytest.raises(ValueError, match="isn't a kind pattern"):
        kind_pattern(pattern)


def test_a_spec_field_takes_a_kind_pattern_as_text() -> None:
    kind = TypeAdapter[str](KindPatternText)
    assert kind.validate_python("member_source/*") == "member_source/*"
    with pytest.raises(ValidationError, match="isn't a kind pattern"):
        kind.validate_python("member_*")
