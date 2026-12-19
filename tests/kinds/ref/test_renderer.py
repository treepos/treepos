"""The renderer a ref names to read its file."""

from tests.support.stub_kinds import kinds
from tests.support.walk import built_ok, written

from treepos.kinds.ref.renderer import named_renderer

KINDS = kinds()


def test_a_ref_names_its_renderer_or_none_for_the_runners_default() -> None:
    named = built_ok(
        written("ref/file", "docs", file="d.yaml", renderer=written("renderer/none")), KINDS
    )
    assert named_renderer(named) == "renderer/none"
    assert named_renderer(built_ok(written("ref/file", "docs", file="d.yaml"), KINDS)) is None
