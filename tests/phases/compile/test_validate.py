"""Validating one object against its kind, into its spec."""

from typing import Annotated, Any, Self

import pytest
from pydantic import Field, model_validator

from treepos.core.codes import Code
from treepos.core.paths import FieldPath, NodePath
from treepos.framework.catalogue import Catalogue
from treepos.framework.kind import Kind, Role
from treepos.framework.many import Many
from treepos.framework.placed import Placed
from treepos.framework.sets import Set, written_twice
from treepos.framework.spec import Spec
from treepos.phases.compile.validate import validate

NODE = NodePath(("acme",))


class Widget(Spec):
    name: str
    size: int = 1


class Label(Spec):
    text: str
    tags: Set[str] = ()
    few: Annotated[Set[str], Field(max_length=2)] = ()  # at most two, each once
    names: Many[str] = ()  # each names one thing, so is written once, as a rule's handle is

    @model_validator(mode="after")
    def _once(self) -> Self:
        for index, name in enumerate(self.names):
            if name in self.names[:index]:
                raise written_twice(name, "a name names one thing")
        return self


CATALOGUE = Catalogue.build(
    [
        Kind(name="widget", role=Role.OBJECT, spec=Widget),
        Kind(name="label", role=Role.ENTRY, spec=Label, key=lambda label: label.text),
    ]
)


def document(**fields: Any) -> dict[str, Any]:
    return {"kind": "widget", "handle": "w", "spec": {"name": "w"}} | fields


def placed(doc: object) -> Placed[Any]:
    outcome = validate(doc, catalogue=CATALOGUE, node=NODE)
    assert outcome.findings == ()
    assert outcome.value is not None
    return outcome.value


def problems(doc: object) -> list[tuple[Code, str, str]]:
    outcome = validate(doc, catalogue=CATALOGUE, node=NODE)
    assert outcome.value is None
    assert all(f.node == NODE for f in outcome.findings)
    return [(f.code, str(f.at), f.summary) for f in outcome.findings]


class TestValid:
    def test_an_object_reads_into_its_kinds_spec_with_its_defaults(self) -> None:
        assert placed(document()).spec == Widget(name="w", size=1)

    def test_the_envelope_is_kept_beside_the_spec(self) -> None:
        result = placed(document(description="for testing"))
        assert (result.handle, result.description) == ("w", "for testing")

    def test_a_value_written_again_in_a_set_is_read_once_with_a_warning(self) -> None:
        label = {"kind": "label", "spec": {"text": "hi", "tags": ["a", "b", "a"]}}
        outcome = validate(label, catalogue=CATALOGUE, node=NODE)
        assert outcome.value is not None
        assert outcome.value.spec.tags == ("a", "b")
        [warned] = outcome.findings
        assert (warned.code, str(warned.at), warned.summary) == (
            Code.VALUE_REPEATED,
            "spec.tags",
            "'a' written again in this list, so each is read once",
        )

    def test_an_entry_needs_no_handle(self) -> None:
        label = {"kind": "label", "spec": {"text": "hi"}}
        assert placed(label).handle is None


class TestInvalid:
    def test_a_list_too_long_with_each_value_once_is_an_error_beside_its_repeat(self) -> None:
        label = {"kind": "label", "spec": {"text": "hi", "few": ["a", "b", "c", "a"]}}
        found = {(code, at) for code, at, _ in problems(label)}
        assert found == {(Code.SCHEMA_INVALID, "spec.few"), (Code.VALUE_REPEATED, "spec.few")}

    def test_a_list_long_only_with_its_repeat_is_read_once_with_a_warning(self) -> None:
        label = {"kind": "label", "spec": {"text": "hi", "few": ["a", "b", "a"]}}
        outcome = validate(label, catalogue=CATALOGUE, node=NODE)
        assert outcome.value is not None
        assert outcome.value.spec.few == ("a", "b")
        assert [f.code for f in outcome.findings] == [Code.VALUE_REPEATED]

    def test_a_repeat_in_each_of_two_lists_is_a_warning_at_each(self) -> None:
        label = {"kind": "label", "spec": {"text": "hi", "tags": ["a", "a"], "few": ["b", "b"]}}
        outcome = validate(label, catalogue=CATALOGUE, node=NODE)
        assert outcome.value is not None
        assert sorted(str(f.at) for f in outcome.findings) == ["spec.few", "spec.tags"]

    def test_a_repeat_beside_an_error_is_still_only_a_warning(self) -> None:
        label = {"kind": "label", "spec": {"text": 1, "tags": ["a", "a"]}}
        found = {(code, at) for code, at, _ in problems(label)}
        assert found == {(Code.SCHEMA_INVALID, "spec.text"), (Code.VALUE_REPEATED, "spec.tags")}

    def test_a_value_written_twice_where_it_names_one_thing_is_a_duplicate_entry(self) -> None:
        label = {"kind": "label", "spec": {"text": "hi", "names": ["a", "a"]}}
        [(code, at, summary)] = problems(label)
        assert (code, at) == (Code.DUPLICATE_ENTRY, "spec")
        assert summary == "'a' is written twice: a name names one thing"

    def test_a_field_the_kind_doesnt_have_is_unknown(self) -> None:
        [(code, at, summary)] = problems(document(spec={"name": "w", "width": 3}))
        assert (code, at) == (Code.UNKNOWN_FIELD, "spec.width")
        assert summary == "isn't a field of widget"

    @pytest.mark.parametrize(
        ("doc", "at", "problem"),
        [
            (["a list"], "", "no mapping"),
            ({"spec": {}}, "kind", "kind is required"),
            (
                document(kind="gizmo"),
                "kind",
                "'gizmo' isn't a kind this engine knows; it knows label",
            ),
            (document(kind=3), "kind", "kind is required, as a string"),
            (
                {k: v for k, v in document().items() if k != "handle"},
                "handle",
                "is required",
            ),
            # a rule's own message is the summary: the handle's here
            (document(handle="Has-Caps"), "handle", "'Has-Caps' isn't a handle: lowercase letters"),
            (document(spec=None), "spec", "is a mapping, and is written empty"),
        ],
    )
    def test_any_other_mistake_is_schema_invalid_at_its_field(
        self, doc: object, at: str, problem: str
    ) -> None:
        [(code, where, summary)] = problems(doc)
        assert (code, where) == (Code.SCHEMA_INVALID, at)
        assert problem in summary

    def test_every_problem_in_one_object_is_reported(self) -> None:
        found = problems(document(handle="x_y", spec={"size": "big"}))
        assert sorted(at for _, at, _ in found) == ["handle", "spec.name", "spec.size"]


def test_a_findings_field_path_is_where_it_was_written() -> None:
    outcome = validate(document(spec={"name": 3}), catalogue=CATALOGUE, node=NODE)
    assert [f.at for f in outcome.findings] == [FieldPath(("spec", "name"))]
