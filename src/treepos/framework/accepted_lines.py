"""Checks across the catalogue that each holder accepts lines that exist.

A holder never accepts an implementation by name: it accepts the contract, so it takes every
implementation of it. A slot that couldn't take every implementation needs another interface.
"""

from collections.abc import Mapping
from typing import Any

from treepos.core.versions import Line
from treepos.framework.errors import DefinitionError
from treepos.framework.kind import KindDef


def check_accepts(lines: Mapping[str, Mapping[Line, KindDef[Any]]]) -> None:
    for compiled in lines.values():
        for definition in compiled.values():
            _check(definition, lines)


def _check(definition: KindDef[Any], lines: Mapping[str, Mapping[Line, Any]]) -> None:
    for path, kinds in definition.accepts.items():
        _check_field(f"{definition.name} {definition.line} {path}", kinds, lines)


def _check_field(
    holder: str, kinds: Mapping[str, frozenset[Line]], lines: Mapping[str, Mapping[Line, Any]]
) -> None:
    for held, accepted in kinds.items():
        if held not in lines:
            raise DefinitionError(f"{holder} accepts {held}, which is no kind")
        if "/" in held:
            contract = held.split("/")[0]
            raise DefinitionError(f"{holder} accepts {held}: accept its contract, {contract}")
        if missing := sorted(accepted - set(lines[held])):
            listed = ", ".join(map(str, missing))
            raise DefinitionError(f"{holder} accepts {held} {listed}, which {held} doesn't declare")
