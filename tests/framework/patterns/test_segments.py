"""Kind and version patterns: a name split into segments, with `*` only as a whole last one."""

import pytest
from hypothesis import given
from hypothesis import strategies as st
from pydantic import TypeAdapter, ValidationError

from treepos.framework.patterns.segments import (
    KindPatternText,
    VersionPatternText,
    kind_pattern,
    version_pattern,
)


@pytest.mark.parametrize(
    ("pattern", "kind", "matches"),
    [
        ("repository", "repository", True),
        ("repository", "repository_config", False),
        ("member_source/*", "member_source/list", True),
        ("member_source/*", "member_source", False),
        ("member_source/*", "member_sources/list", False),
        ("*", "repository", True),
        ("*", "secret_source/sops", True),
    ],
)
def test_a_kind_pattern_matches_a_kind_or_every_implementation(
    pattern: str, kind: str, matches: bool
) -> None:
    assert kind_pattern(pattern).matches(kind) is matches


@pytest.mark.parametrize(
    ("pattern", "version", "matches"),
    [
        ("0.1.0", "0.1.0", True),
        ("0.1.*", "0.1.7", True),
        ("0.1.*", "0.2.0", False),
        ("0.*", "0.9.1", True),
    ],
)
def test_a_version_pattern_matches_a_version_or_its_patches(
    pattern: str, version: str, matches: bool
) -> None:
    assert version_pattern(pattern).matches(version) is matches


@pytest.mark.parametrize("pattern", ["member_*", "*/list", "a//b", ""])
def test_a_kind_pattern_with_a_star_anywhere_but_a_whole_last_segment_is_refused(
    pattern: str,
) -> None:
    with pytest.raises(ValueError, match="isn't a kind pattern"):
        kind_pattern(pattern)


@pytest.mark.parametrize("pattern", ["0.*.1", "0.1*", "0..1"])
def test_a_version_pattern_with_a_star_anywhere_but_last_is_refused(pattern: str) -> None:
    with pytest.raises(ValueError, match="isn't a version pattern"):
        version_pattern(pattern)


SEGMENT = st.sampled_from(["a", "b", "c"])
VALUES = st.lists(SEGMENT, min_size=1, max_size=3).map("/".join)
PATTERNS = st.one_of(VALUES, VALUES.map(lambda v: f"{v}/*"), st.just("*"))


@given(PATTERNS, PATTERNS, VALUES)
def test_what_a_pattern_inside_another_matches_the_other_matches_too(
    inner: str, outer: str, value: str
) -> None:
    a, b = kind_pattern(inner), kind_pattern(outer)
    if a.inside(b) and a.matches(value):
        assert b.matches(value)


@pytest.mark.parametrize(
    ("inner", "outer", "inside"),
    [
        ("member_source/list", "member_source/*", True),
        ("member_source", "member_source/*", False),
        ("member_source/*", "member_source/*", True),
        ("member_source/*", "*", True),
        ("*", "member_source/*", False),
        ("*", "*", True),
        ("repository", "repository", True),
        ("repository/*", "repository", False),
    ],
)
def test_one_kind_pattern_lies_inside_another_when_its_segments_start_with_its_own(
    inner: str, outer: str, inside: bool
) -> None:
    assert kind_pattern(inner).inside(kind_pattern(outer)) is inside


@pytest.mark.parametrize(
    ("inner", "outer", "inside"),
    [
        ("0.1.*", "0.*", True),
        ("0.1.0", "0.1.*", True),
        ("0.1", "0.1.*", False),
        ("0.*", "0.1.*", False),
    ],
)
def test_one_version_pattern_lies_inside_another_the_same_way(
    inner: str, outer: str, inside: bool
) -> None:
    assert version_pattern(inner).inside(version_pattern(outer)) is inside


VERSIONS = st.lists(st.sampled_from(["0", "1"]), min_size=1, max_size=3).map(".".join)
VERSION_PATTERNS = st.one_of(VERSIONS, VERSIONS.map(lambda v: f"{v}.*"), st.just("*"))


@given(VERSION_PATTERNS, VERSION_PATTERNS, VERSIONS)
def test_what_a_version_pattern_inside_another_matches_the_other_matches_too(
    inner: str, outer: str, value: str
) -> None:
    a, b = version_pattern(inner), version_pattern(outer)
    if a.inside(b) and a.matches(value):
        assert b.matches(value)


def test_a_spec_field_takes_kind_and_version_patterns_as_text() -> None:
    kind, version = TypeAdapter[str](KindPatternText), TypeAdapter[str](VersionPatternText)
    assert (kind.validate_python("member_source/*"), version.validate_python("0.1.*")) == (
        "member_source/*",
        "0.1.*",
    )
    with pytest.raises(ValidationError, match="isn't a kind pattern"):
        kind.validate_python("member_*")
    with pytest.raises(ValidationError, match="isn't a version pattern"):
        version.validate_python("0.*.1")
