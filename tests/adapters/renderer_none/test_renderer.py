"""The `none` renderer."""

from treepos.adapters.renderer_none.renderer import NoneRenderer
from treepos.ports.renderer import Scope


def test_it_reads_only_the_entry_file() -> None:
    read: list[str] = []

    def reader(path: str) -> str:
        read.append(path)
        return "a: 1\n"

    rendered = NoneRenderer().render(Scope(entry="base.yaml", read=reader))
    assert (rendered.value, rendered.files, read) == ({"a": 1}, ("base.yaml",), ["base.yaml"])
