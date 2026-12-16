"""An object's values: the fields its content writes, its kind's defaults, and the values as it
ends up, a refused write back to its default."""

from typing import Annotated

from treepos.framework.holds import Held, Holds
from treepos.framework.many import Many
from treepos.framework.spec import Spec
from treepos.kinds.policy.evaluate.values import (
    MISSING,
    at,
    default_at,
    dumped,
    effective,
    written,
)
from treepos.kinds.policy.patterns.field_path import field_path


class Github(Spec):
    name: str
    privacy: str = "secret"
    tags: Many[str] = ("a",)


class Thing(Spec):
    github: Github
    size: int = 1


def thing(**fields: object) -> Thing:
    return Thing.model_validate({"github": {"name": "devs"}} | fields)


def test_a_nested_models_fields_are_written_as_its_content_sets_them() -> None:
    assert written(thing()) == (("github", "name"),)
    assert written(thing(size=2, github={"name": "x", "tags": []})) == (
        ("github", "name"),
        ("github", "tags"),
        ("size",),
    )


def test_a_fields_default_is_its_kinds_and_a_required_one_has_none() -> None:
    assert default_at(Thing, ("size",)) == 1
    assert default_at(Thing, ("github", "privacy")) == "secret"
    assert default_at(Thing, ("github", "tags")) == ["a"]
    assert default_at(Thing, ("github", "name")) is MISSING
    assert default_at(Thing, ("nothing",)) is MISSING


def test_a_refused_write_ends_up_its_default_or_no_value() -> None:
    values = effective(
        thing(size=5, github={"name": "x", "privacy": "closed"}),
        [("size",), ("github", "privacy"), ("github", "name")],
    )
    assert values == {"github": {"privacy": "secret", "tags": ["a"]}, "size": 1}


def test_values_are_found_at_a_path_each_element_where_it_steps_into_a_list() -> None:
    values = {"a": [{"id": 1}, {"id": 2}], "b": 3}
    assert at(values, field_path("a[].id")) == [1, 2]
    assert at(values, field_path("b")) == [3]
    assert at(values, field_path("c")) is None
    assert at(values, field_path("b[]")) is None


def test_a_default_is_found_inside_a_default_list_by_index_and_none_past_its_end() -> None:
    assert default_at(Thing, ("github", "tags", 0)) == "a"
    assert default_at(Thing, ("github", "tags", 1)) is MISSING
    assert default_at(Thing, ("size", "inside")) is MISSING  # a scalar has nothing inside


def test_a_refused_path_with_nothing_there_leaves_the_values_as_they_are() -> None:
    assert effective(thing(), [("github", "missing", "deeper")]) == effective(thing(), [])


def test_a_refused_element_of_a_list_of_values_is_left_out_of_it() -> None:
    written_tags = thing(github={"name": "x", "tags": ["b", "c", "d"]})
    values = effective(written_tags, [("github", "tags", 0), ("github", "tags", 2)])
    assert values["github"]["tags"] == ["c"]


class Person(Spec):
    id: int
    role: str = "read"
    note: str | None = None


class Team(Spec):
    people: Many[Person] = ()


def test_a_list_of_values_is_written_element_by_element_and_empty_as_the_list() -> None:
    people = Team.model_validate({"people": [{"id": 1, "role": "write"}, {"id": 2}]})
    assert written(people) == (("people", 0, "id"), ("people", 0, "role"), ("people", 1, "id"))
    assert written(Team.model_validate({"people": []})) == (("people",),)


def test_a_refused_field_of_an_element_goes_back_to_its_default() -> None:
    people = Team.model_validate({"people": [{"id": 1, "role": "write", "note": "x"}]})
    values = effective(people, [("people", 0, "role"), ("people", 0, "note")])
    assert values["people"] == [{"id": 1, "role": "read", "note": None}]


def test_a_star_reads_each_field_there_and_nothing_under_a_list() -> None:
    values = dumped(thing(github={"name": "x", "privacy": "closed"}))
    assert at(values, field_path("github.*")) == ["x", "closed", ["a"]]
    assert at(values, field_path("github.tags.*")) is None


class Holder(Spec):
    renderer: Annotated[Held | None, Holds("renderer")] = None
    items: Annotated[Many[Held], Holds("renderer")] = ()


def test_objects_held_in_a_list_are_written_as_the_list() -> None:
    held: dict[str, object] = {"kind": "renderer/none", "spec": {}}
    assert written(Holder.model_validate({"items": [held, held]})) == (("items",),)


def test_a_check_reads_an_object_held_in_a_field_only_by_its_kind() -> None:
    held = {"kind": "renderer/none", "spec": {"strict": True}}
    values = dumped(Holder.model_validate({"renderer": held, "items": [held]}))
    assert at(values, field_path("renderer.kind")) == ["renderer/none"]
    assert at(values, field_path("renderer.spec")) is None
    assert at(values, field_path("items[].kind")) is None
    assert at(values, field_path("items")) is not None


class Note(Spec):
    text: str | None = None


class Notes(Spec):
    notes: Many[Note] = ()
    maybe: Many[Person] | None = None


def test_an_element_written_empty_is_a_write_of_its_own_place() -> None:
    notes = Notes.model_validate({"notes": [{}, {"text": "x"}]})
    assert written(notes) == (("notes", 0), ("notes", 1, "text"))


def test_a_refused_field_of_an_element_of_an_optional_list_goes_back_to_its_default() -> None:
    notes = Notes.model_validate({"maybe": [{"id": 1, "role": "write"}]})
    assert effective(notes, [("maybe", 0, "role")])["maybe"] == [
        {"id": 1, "role": "read", "note": None}
    ]
