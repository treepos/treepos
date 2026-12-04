"""The `ref` contract 0.1: what every ref has, its renderer."""

from tests.support.walk import built, written


def test_a_ref_may_name_its_renderer() -> None:
    renderer = written("renderer/none")
    ref, findings = built(written("ref/file", "docs", file="docs.yaml", renderer=renderer))
    assert findings == []
    assert ref is not None
    assert [c.built.placed.definition.name for c in ref.children] == ["renderer/none"]


def test_a_ref_that_names_none_has_no_renderer_of_its_own() -> None:
    ref, _ = built(written("ref/file", "docs", file="docs.yaml"))
    assert ref is not None
    assert ref.placed.spec.renderer is None
    assert ref.children == ()


def test_a_ref_needs_a_handle() -> None:
    _, findings = built(written("ref/file", file="docs.yaml"))
    assert findings == ["handle: is required"]
