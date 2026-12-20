"""A field path pattern: a field with everything under it, only what's under it, or every field."""

import pytest
from pydantic import TypeAdapter, ValidationError

from treepos.kinds.policy.patterns.field_path import (
    Concrete,
    DefaultPathText,
    PathText,
    allowed,
    field_path,
    names,
)

COLLABORATOR_ID = ("github", "access", "collaborators", 2, "id")


@pytest.mark.parametrize(
    ("pattern", "path", "covers"),
    [
        ("github.name", ("github", "name"), True),
        ("github.access", ("github", "access", "teams", 0, "role"), True),
        ("github.name", ("github",), False),
        ("github.name", ("github", "id"), False),
        ("github.id", ("github", "name"), False),
        ("Name", ("Name",), True),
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
    "pattern", ["", "github.", "github..name", "*.name", "github.na-me", "github[]x", "a.b.*.c"]
)
def test_anything_but_names_each_elements_and_a_last_star_is_refused(pattern: str) -> None:
    with pytest.raises(ValueError, match="isn't a field path"):
        field_path(pattern)


def test_an_index_is_an_integer_never_a_boolean() -> None:
    assert not field_path("a[]").covers(("a", True))


def test_a_spec_field_takes_a_field_path_as_text() -> None:
    adapter = TypeAdapter[str](PathText)
    assert adapter.validate_python("github.access[].id") == "github.access[].id"
    with pytest.raises(ValidationError, match="isn't a field path"):
        adapter.validate_python("github..name")


@pytest.mark.parametrize("path", ["a.*", "*", "a[].b", "a[].*", "a.b"])
def test_any_path_takes_every_form(path: str) -> None:
    assert TypeAdapter[str](PathText).validate_python(path) == path


@pytest.mark.parametrize("path", ["a.b", "a[].b", "a[].b[].c"])
def test_a_defaults_path_takes_each_element(path: str) -> None:
    assert TypeAdapter[str](DefaultPathText).validate_python(path) == path


@pytest.mark.parametrize("path", ["a.*", "*", "a[].*"])
def test_a_defaults_path_never_takes_a_star_as_its_fields_are_the_kinds(path: str) -> None:
    with pytest.raises(ValidationError, match="which fields there are is the kind's"):
        TypeAdapter[str](DefaultPathText).validate_python(path)
    assert allowed(path, opened=True) == path


def test_a_place_names_each_index_as_every_element() -> None:
    assert names(COLLABORATOR_ID) == ("github", "access", "collaborators", "[]", "id")
