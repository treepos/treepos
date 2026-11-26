"""The `none` renderer, against the renderer contract."""

from tests.contracts.renderer import ENTRY, Recorded, RendererContract

from treepos.adapters.renderer_none.renderer import NoneRenderer
from treepos.ports.renderer import Renderer


class TestNoneRenderer(RendererContract):
    def make(self) -> Renderer:
        return NoneRenderer()

    def test_it_reads_the_entry_file_and_nothing_beside_it(self) -> None:
        scope = Recorded({ENTRY: "a: 1\n", ".treepos/lib.yaml": "b: 2\n"})
        assert self.make().render(scope.scope).files == (ENTRY,)
        assert scope.reads == [ENTRY]
