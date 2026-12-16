"""A field path pattern: a field with everything under it, only what's under it, or every field."""

import pytest
from pydantic import TypeAdapter, ValidationError

from treepos.kinds.policy.patterns.field_path import (
    CheckPathText,
    Concrete,
    PlainPathText,
    allowed,
    field_path,
)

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


def test_an_index_is_an_integer_never_a_boolean() -> None:
    assert not field_path("a[]").covers(("a", True))


def test_a_spec_field_takes_a_field_path_as_text() -> None:
    adapter = TypeAdapter[str](CheckPathText)
    assert adapter.validate_python("github.access[].id") == "github.access[].id"
    with pytest.raises(ValidationError, match="isn't a field path"):
        adapter.validate_python("github..name")


@pytest.mark.parametrize(
    ("path", "elements", "opened", "refused"),
    [
        ("a.*", True, True, None),
        ("a[].b", True, False, None),
        ("a[].b", False, True, "can't step into a list's elements"),
        ("a.*", True, False, "names many fields"),
        ("*", False, False, "names many fields"),
    ],
)
def test_each_use_takes_only_the_forms_it_allows(
    path: str, elements: bool, opened: bool, refused: str | None
) -> None:
    if refused is None:
        assert allowed(path, elements=elements, opened=opened) == path
    else:
        with pytest.raises(ValueError, match=refused):
            allowed(path, elements=elements, opened=opened)


def test_a_plain_path_takes_neither_elements_nor_a_star() -> None:
    adapter = TypeAdapter[str](PlainPathText)
    assert adapter.validate_python("github.name") == "github.name"
    for path in ("github[]", "github.*"):
        with pytest.raises(ValidationError):
            adapter.validate_python(path)
