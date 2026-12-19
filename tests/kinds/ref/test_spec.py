"""The `ref` contract: what every ref has, its renderer."""

from tests.support.stub_kinds import kinds
from tests.support.walk import built, built_codes, built_ok, written

from treepos.core.codes import Code

KINDS = kinds()


def test_a_ref_may_name_its_renderer() -> None:
    renderer = written("renderer/none")
    ref = built_ok(written("ref/file", "docs", file="docs.yaml", renderer=renderer), KINDS)
    assert [c.built.placed.definition.name for c in ref.children] == ["renderer/none"]


def test_a_ref_that_names_none_has_no_renderer_of_its_own() -> None:
    ref, _ = built(written("ref/file", "docs", file="docs.yaml"), KINDS)
    assert ref is not None
    assert ref.placed.spec.renderer is None
    assert ref.children == ()


def test_a_ref_needs_a_handle() -> None:
    assert built_codes(written("ref/file", file="docs.yaml"), KINDS) == [
        ("handle", Code.SCHEMA_INVALID)
    ]
