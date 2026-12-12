"""Validating one object against its kind, into its spec."""

from typing import Any, Self

import pytest
from pydantic import model_validator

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
        Kind(name="label", role=Role.ENTRY, spec=Label),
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

    def test_a_value_written_again_in_a_set_is_read_once(self) -> None:
        label = {"kind": "label", "spec": {"text": "hi", "tags": ["a", "b", "a"]}}
        assert placed(label).spec.tags == ("a", "b")

    def test_an_entry_needs_no_handle(self) -> None:
        label = {"kind": "label", "spec": {"text": "hi"}}
        assert placed(label).handle is None


class TestInvalid:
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
