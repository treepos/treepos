"""Checks across the catalogue that a field holds nodes or contents, never both.

So the file a ref in that field brings in is always one node's input: a child node's entry file,
or a file of the node holding the ref.
"""

from collections.abc import Mapping
from typing import Any

from treepos.framework.errors import DefinitionError
from treepos.framework.holds import holding_fields
from treepos.framework.kind import KindDef


def check_node_fields(kinds: Mapping[str, KindDef[Any]]) -> None:
    for name, definition in kinds.items():
        for holds in holding_fields(definition.spec).values():
            nodes = {k: kinds[k].kind.may_be_node for k in holds.kinds if k in kinds}
            if len(set(nodes.values())) > 1:
                held = ", ".join(holds.kinds)
                raise DefinitionError(f"{name}: a field holds both nodes and contents: {held}")
