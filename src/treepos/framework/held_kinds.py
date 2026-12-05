"""Checks across the catalogue that each field holding objects holds kinds that exist.

A field never holds an implementation by name: it holds the contract, so it takes every
implementation of it. A slot that couldn't take every implementation needs another interface.
"""

from collections.abc import Mapping
from typing import Any

from treepos.framework.errors import DefinitionError
from treepos.framework.holds import holding_fields
from treepos.framework.kind import KindDef


def check_held_kinds(kinds: Mapping[str, KindDef[Any]]) -> None:
    for name, definition in kinds.items():
        for path, holds in holding_fields(definition.spec).items():
            for held in holds.kinds:
                if held not in kinds:
                    raise DefinitionError(f"{name} {path} holds {held}, which is no kind")
                if "/" in held:
                    contract = held.split("/")[0]
                    raise DefinitionError(
                        f"{name} {path} holds {held}: hold its contract, {contract}"
                    )
