"""Checks across the catalogue that each implementation fills a contract that exists."""

from collections.abc import Mapping
from typing import Any

from treepos.framework.errors import DefinitionError
from treepos.framework.holds import holding_fields
from treepos.framework.kind import KindDef, Role


def check_interfaces(kinds: Mapping[str, KindDef[Any]]) -> None:
    """Every implementation's contract exists, and its spec extends the contract's, holding in each
    of the contract's fields what the contract holds there."""
    for name, definition in kinds.items():
        contract = definition.kind.implements
        if contract is None:
            continue
        filled = kinds.get(contract)
        if filled is None or filled.kind.role is not Role.CONTRACT:
            raise DefinitionError(f"{name} implements {contract}, which is no contract")
        if not issubclass(definition.spec, filled.spec):
            raise DefinitionError(f"{name}: its spec must extend {contract}'s")
        own = holding_fields(definition.spec)
        for path, holds in holding_fields(filled.spec).items():
            if path not in own or set(own[path].kinds) != set(holds.kinds):
                raise DefinitionError(f"{name}: {path} holds what its contract's {path} does")
