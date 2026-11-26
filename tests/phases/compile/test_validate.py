"""Validating one object against its kind and version, into the kind's model."""

from typing import Any

import pytest

from treepos.core.codes import Code
from treepos.core.paths import FieldPath, NodePath
from treepos.framework.catalogue import Catalogue
from treepos.framework.errors import DefinitionError
from treepos.framework.kind import Kind, Role, Version
from treepos.framework.spec import Spec
from treepos.phases.compile.placed import Placed
from treepos.phases.compile.validate import validate

NODE = NodePath(("acme",))


class WidgetSpec0_1(Spec):
    name: str
    size: int = 1  # 0.1's default, which a file at 0.1 keeps whatever later lines say


class Widget(Spec):
    """The model, which is also 0.2's spec: it measures in two dimensions."""

    name: str
    width: int = 2
    height: int = 2


def widget_from_0_1(spec: WidgetSpec0_1) -> Widget:
    return Widget(name=spec.name, width=spec.size, height=spec.size)


class LabelSpec0_1(Spec):
    text: str


CATALOGUE = Catalogue.build(
    [
        Kind(
            name="widget",
            role=Role.OBJECT,
            model=Widget,
            versions=(
                Version(line="0.1", spec=WidgetSpec0_1, to_model=widget_from_0_1),
                Version(line="0.2", spec=Widget),
            ),
        ),
        Kind(
            name="label",
            role=Role.ENTRY,
            model=LabelSpec0_1,
            versions=(Version(line="0.1", spec=LabelSpec0_1),),
        ),
    ]
)


def document(**fields: Any) -> dict[str, Any]:
    return {"kind": "widget", "version": "0.1.0", "handle": "w", "spec": {"name": "w"}} | fields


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
    def test_every_version_reads_into_the_kinds_model_with_its_own_defaults(self) -> None:
        old = placed(document())
        assert old.spec == Widget(name="w", width=1, height=1)
        new = placed(document(version="0.2.3", spec={"name": "w"}))
        assert new.spec == Widget(name="w", width=2, height=2)
        assert (str(old.version), str(new.definition.line)) == ("0.1.0", "0.2")

    def test_the_envelope_is_kept_beside_the_model(self) -> None:
        result = placed(document(description="for testing"))
        assert (result.handle, result.description) == ("w", "for testing")

    def test_an_entry_needs_no_handle(self) -> None:
        label = {"kind": "label", "version": "0.1.0", "spec": {"text": "hi"}}
        assert placed(label).handle is None

    def test_where_a_handle_is_optional_it_is_left_out_never_null(self) -> None:
        label = {"kind": "label", "version": "0.1.0", "handle": None, "spec": {"text": "hi"}}
        [(code, at, summary)] = problems(label)
        assert (code, at, summary) == (
            Code.SCHEMA_INVALID,
            "handle",
            "leave it out rather than writing null",
        )


class TestInvalid:
    def test_a_field_the_version_doesnt_have_is_unknown(self) -> None:
        [(code, at, summary)] = problems(document(spec={"name": "w", "width": 3}))
        assert (code, at) == (Code.UNKNOWN_FIELD, "spec.width")
        assert summary == "isn't a field of widget 0.1"

    def test_so_is_one_beside_the_envelope(self) -> None:
        [(code, at, _)] = problems(document(metadata={}))
        assert (code, at) == (Code.UNKNOWN_FIELD, "metadata")

    @pytest.mark.parametrize(
        ("doc", "at", "problem"),
        [
            (["a list"], "", "no mapping"),
            ({"version": "0.1.0", "spec": {}}, "kind", "kind is required"),
            (
                document(kind="gizmo"),
                "kind",
                "'gizmo' isn't a kind this engine knows; it knows label",
            ),
            (document(kind=3), "kind", "kind is required, as a string"),
            (document(version=0.1), "version", "widget: version must be MAJOR.MINOR.PATCH"),
            (document(version="0.3.0"), "version", "widget: this file needs schema 0.3"),
            (document(handle=None), "handle", "leave it out rather than writing null"),
            (document(description=None), "description", "leave it out"),
            (
                {k: v for k, v in document().items() if k != "handle"},
                "handle",
                "is required",
            ),
            (document(handle="Has-Caps"), "handle", "'Has-Caps' isn't a handle: lowercase letters"),
            (document(handle="a--b"), "handle", "single hyphens"),
            (document(handle="a" * 65), "handle", "at most 64"),
            (document(spec=None), "spec", "Input should be a valid dictionary"),
            (document(spec={"name": "w", "size": "2"}), "spec.size", "valid integer"),
        ],
    )
    def test_anything_else_wrong_is_schema_invalid(
        self, doc: object, at: str, problem: str
    ) -> None:
        [(code, where, summary)] = problems(doc)
        assert (code, where) == (Code.SCHEMA_INVALID, at)
        assert problem in summary

    def test_every_problem_in_one_object_is_reported(self) -> None:
        found = problems(document(handle="x_y", spec={"size": "big"}))
        assert sorted(at for _, at, _ in found) == ["handle", "spec.name", "spec.size"]


def test_a_converter_that_fails_on_a_valid_spec_is_the_kinds_bug() -> None:
    def broken(spec: WidgetSpec0_1) -> Widget:
        return Widget.model_validate({"name": spec.name, "width": "wide"})

    catalogue = Catalogue.build(
        [
            Kind(
                name="widget",
                role=Role.OBJECT,
                model=Widget,
                versions=(Version(line="0.1", spec=WidgetSpec0_1, to_model=broken),),
            )
        ]
    )
    with pytest.raises(DefinitionError, match=r"widget 0\.1: to_model failed on a valid spec"):
        validate(document(), catalogue=catalogue, node=NODE)


def test_a_findings_field_path_is_where_it_was_written() -> None:
    outcome = validate(document(spec={"name": 3}), catalogue=CATALOGUE, node=NODE)
    assert [f.at for f in outcome.findings] == [FieldPath(("spec", "name"))]
