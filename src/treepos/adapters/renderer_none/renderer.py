"""The `none` renderer: the entry file as it is, parsed as strict YAML 1.2."""

from treepos.adapters.renderer_none.parse import parse
from treepos.ports.renderer import Rendered, Scope


class NoneRenderer:
    """Executes nothing: reads only the entry file, never the files beside it."""

    def render(self, scope: Scope) -> Rendered:
        return parse(scope.read(scope.entry), file=scope.entry)
