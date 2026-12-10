"""A field path pattern: a field with everything under it, only what's under it, or every field."""

import pytest
from hypothesis import given
from hypothesis import strategies as st
from pydantic import TypeAdapter, ValidationError

from treepos.kinds.policy.patterns.field_path import Concrete, FieldPathText, field_path

COLLABORATOR_ID = ("github", "access", "collaborators", 2, "id")


@pytest.mark.parametrize(
    ("pattern", "path", "covers"),
    [
        ("github.name", ("github", "name"), True),
        ("github.access", ("github", "access", "teams", 0, "role"), True),
        ("github.name", ("github",), False),
        ("github.*", ("github", "name"), True),
        ("github.*", ("github",), False),
        ("*", ("github",), True),
        ("*", ("rules", 0), True),
        ("github.access.collaborators[].id", COLLABORATOR_ID, True),
        ("github.access.collaborators[].id", ("github", "access", "collaborators", "id"), False),
        ("github.access.collaborators[]", ("github", "access", "collaborators", 0, "role"), True),
    ],
)
def test_a_pattern_covers_a_field_and_what_its_under(
    pattern: str, path: Concrete, covers: bool
) -> None:
    assert field_path(pattern).covers(path) is covers


@pytest.mark.parametrize(
    "pattern", ["", "github..name", "*.name", "github.na-me", "github[]x", "a.b.*.c"]
)
def test_anything_but_names_each_elements_and_a_last_star_is_refused(pattern: str) -> None:
    with pytest.raises(ValueError, match="isn't a field path"):
        field_path(pattern)


@pytest.mark.parametrize(
    ("inner", "outer", "inside"),
    [
        ("github.name", "github.*", True),
        ("github.*", "github", True),
        ("github", "github.*", False),
        ("github.*", "github.*", True),
        ("github.name", "github.name", True),
        ("github", "*", True),
        ("*", "github", False),
        ("a[].id", "a[]", True),
        ("a[].id", "a", True),
        ("a[]", "a.b", False),
        ("a[]", "a.*", True),
        ("a.*", "a[]", False),
    ],
)
def test_one_pattern_lies_inside_another_when_it_covers_no_more(
    inner: str, outer: str, inside: bool
) -> None:
    assert field_path(inner).inside(field_path(outer)) is inside


NAMES = st.lists(st.sampled_from(["a", "b", "a[]"]), min_size=1, max_size=3)
PATTERNS = st.one_of(
    NAMES.map(".".join), NAMES.map(lambda names: ".".join(names) + ".*"), st.just("*")
)
PATHS = st.lists(st.sampled_from(["a", "b", 0, 1]), min_size=1, max_size=4).map(tuple)


@given(PATTERNS, PATTERNS, PATHS)
def test_what_a_pattern_inside_another_covers_the_other_covers_too(
    inner: str, outer: str, path: Concrete
) -> None:
    a, b = field_path(inner), field_path(outer)
    if a.inside(b) and a.covers(path):
        assert b.covers(path)


def test_an_index_is_an_integer_never_a_boolean() -> None:
    assert not field_path("a[]").covers(("a", True))


def test_a_spec_field_takes_a_field_path_as_text() -> None:
    adapter = TypeAdapter[str](FieldPathText)
    assert adapter.validate_python("github.*") == "github.*"
    with pytest.raises(ValidationError, match="isn't a field path"):
        adapter.validate_python("github..name")
