"""A name pattern: an exact value, a prefix and one `*`, or `*`, matched folding ASCII case."""

import pytest
from hypothesis import given
from hypothesis import strategies as st
from pydantic import TypeAdapter, ValidationError

from treepos.kinds.policy.patterns.name import NamePatternText, name_pattern


@pytest.mark.parametrize(
    ("pattern", "value", "matches"),
    [
        ("platform-api", "platform-api", True),
        ("platform-api", "Platform-API", True),
        ("platform-api", "platform-api-v2", False),
        ("platform-*", "platform-api-v2", True),
        ("platform-*", "platform-", False),
        ("platform-*", "platform", False),
        ("platform-data-*", "platform-database", False),
        ("Platform *", "Platform Security", True),
        ("*", "anything", True),
        ("*", "", False),
        ("release\\*", "release*", True),
        ("release\\*", "release-1", False),
        ("a\\\\b", "a\\b", True),
        ("İ*", "i-x", False),  # only ASCII folds: a dotted capital I is no i
    ],
)
def test_a_pattern_matches_the_value_as_written_folding_ascii_case(
    pattern: str, value: str, matches: bool
) -> None:
    assert name_pattern(pattern).matches(value) is matches


def test_a_value_that_isnt_a_string_never_matches() -> None:
    assert not name_pattern("*").matches(3)


@pytest.mark.parametrize("pattern", ["*-infra", "plat*form", "a**", "a\\b", "a\\", ""])
def test_a_star_anywhere_but_last_or_a_stray_backslash_is_refused(pattern: str) -> None:
    with pytest.raises(ValueError, match="isn't a name pattern"):
        name_pattern(pattern)


@pytest.mark.parametrize(
    ("inner", "outer", "inside"),
    [
        ("platform-data-*", "platform-*", True),
        ("platform-*", "platform-data-*", False),
        ("platform-api", "platform-*", True),
        ("platform", "platform-*", False),
        ("platform-*", "platform", False),
        ("*", "*", True),
        ("*", "platform-*", False),
        ("anything-*", "*", True),
        ("Platform", "platform", True),
        ("platform-", "platform-*", False),
        ("a\\*", "a*", True),
        ("a\\*", "a", False),
        ("a\\*x", "a\\**", True),
        ("a\\**", "a*", True),
    ],
)
def test_one_pattern_lies_inside_another_as_its_prefix_starts_with_the_others(
    inner: str, outer: str, inside: bool
) -> None:
    assert name_pattern(inner).inside(name_pattern(outer)) is inside


TEXT = st.text(alphabet="abAB-*", min_size=1, max_size=6)
WRITTEN = TEXT.map(lambda t: t.replace("*", "\\*"))  # each star a literal one, as written
PATTERNS = st.one_of(WRITTEN, WRITTEN.map(lambda t: f"{t}*"), st.just("*"))


@given(PATTERNS, PATTERNS, TEXT)
def test_what_a_pattern_inside_another_matches_the_other_matches_too(
    inner: str, outer: str, value: str
) -> None:
    a, b = name_pattern(inner), name_pattern(outer)
    if a.inside(b) and a.matches(value):
        assert b.matches(value)


def test_a_spec_field_takes_a_name_pattern_as_text() -> None:
    adapter = TypeAdapter[str](NamePatternText)
    assert adapter.validate_python("platform-*") == "platform-*"
    with pytest.raises(ValidationError, match="isn't a name pattern"):
        adapter.validate_python("*-infra")
