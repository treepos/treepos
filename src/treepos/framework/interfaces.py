"""Checks across the catalogue that each implementation fills a contract that exists."""

from collections.abc import Mapping
from typing import Any

from treepos.core.versions import Line
from treepos.framework.errors import DefinitionError
from treepos.framework.kind import Implements, KindDef, Role

type Lines = Mapping[str, Mapping[Line, KindDef[Any]]]


def check_interfaces(lines: Lines) -> None:
    """Every implementation's contract line exists, and its spec and model extend the contract's."""
    for compiled in lines.values():
        for definition in compiled.values():
            if definition.contract is not None:
                _check_implementation(definition, definition.contract, lines)


def contract_line(where: str, implements: Implements, lines: Lines) -> KindDef[Any]:
    """The contract line `where` implements; one that's no contract's line is a mistake."""
    name, line = implements.kind, implements.line
    compiled = lines.get(name)
    if compiled is None or _role(compiled) is not Role.CONTRACT:
        raise DefinitionError(f"{where} implements {name}, which is no contract")
    contract = compiled.get(line)
    if contract is None:
        raise DefinitionError(f"{where} implements {name} {line}, which {name} doesn't declare")
    return contract


def _check_implementation(definition: KindDef[Any], implements: Implements, lines: Lines) -> None:
    where = f"{definition.name} {definition.line}"
    name, line = implements.kind, implements.line
    contract = contract_line(where, implements, lines)
    if not issubclass(definition.spec, contract.spec):
        raise DefinitionError(f"{where}: its spec must extend {name} {line}'s")
    if not issubclass(definition.kind.model, contract.kind.model):
        raise DefinitionError(f"{where}: its model must extend {name}'s")


def _role(compiled: Mapping[Line, KindDef[Any]]) -> Role:
    return next(iter(compiled.values())).kind.role  # every line of a kind shares its role
