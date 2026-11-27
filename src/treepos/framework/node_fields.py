"""Checks across the catalogue that a field holds nodes or contents, never both.

So the file a ref in that field brings in is always one node's input: a child node's entry file,
or a file of the node holding the ref.
"""

from collections.abc import Mapping
from typing import Any

from treepos.core.versions import Line
from treepos.framework.errors import DefinitionError
from treepos.framework.holds import holding_fields
from treepos.framework.kind import KindDef


def check_node_fields(lines: Mapping[str, Mapping[Line, KindDef[Any]]]) -> None:
    for name, compiled in lines.items():
        for definition in compiled.values():
            for holds in holding_fields(definition.spec).values():
                nodes = {kind: _is_node(lines, kind) for kind in holds.kinds if kind in lines}
                if len(set(nodes.values())) > 1:
                    held = ", ".join(holds.kinds)
                    raise DefinitionError(f"{name}: a field holds both nodes and contents: {held}")


def _is_node(lines: Mapping[str, Mapping[Line, KindDef[Any]]], kind: str) -> bool:
    return next(iter(lines[kind].values())).kind.may_be_node
