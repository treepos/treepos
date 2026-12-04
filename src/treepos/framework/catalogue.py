"""The catalogue: every kind's compiled lines, checked once when it's built.

It's the one holder the phases read definitions from. It's immutable, and a test builds its own
from whichever kinds it needs.
"""

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from treepos.core.versions import Line, SemVer, VersionError, line_for
from treepos.framework.accepted_lines import check_accepts
from treepos.framework.compile import compile_kind
from treepos.framework.errors import DefinitionError
from treepos.framework.interfaces import check_interfaces, contract_line
from treepos.framework.kind import Implements, Kind, KindDef, Role, Version
from treepos.framework.node_fields import check_node_fields

_KIND_NAME = re.compile(r"[a-z]+(_[a-z]+)*(/[a-z]+(_[a-z]+)*)?")


@dataclass(frozen=True)
class Catalogue:
    _lines: Mapping[str, Mapping[Line, KindDef[Any]]]

    @classmethod
    def build(cls, kinds: Iterable[Kind[Any]]) -> Catalogue:
        """Compile every kind's lines; a kind declared wrongly is a `DefinitionError`."""
        lines: dict[str, dict[Line, KindDef[Any]]] = {}
        listed = list(kinds)
        # Contracts first, so an implementation's line can take what its contract line accepts.
        for kind in sorted(listed, key=lambda each: each.role is not Role.CONTRACT):
            if not _KIND_NAME.fullmatch(kind.name):
                raise DefinitionError(
                    f"{kind.name!r} isn't a kind name, such as member_source/list"
                )
            if kind.name in lines:
                raise DefinitionError(f"{kind.name} is declared twice")
            if not kind.versions:
                raise DefinitionError(f"{kind.name} has no versions")
            compiled = lines[kind.name] = {}
            for version in kind.versions:
                inherited = _contract_accepts(kind, version, lines)
                definition = compile_kind(kind, version, inherited=inherited)
                if definition.line in compiled:
                    raise DefinitionError(f"{kind.name} {definition.line} is declared twice")
                compiled[definition.line] = definition
        lines = {kind.name: lines[kind.name] for kind in listed}  # in the order they were listed
        check_accepts(lines)
        check_interfaces(lines)
        check_node_fields(lines)
        return cls(lines)

    @property
    def kinds(self) -> tuple[str, ...]:
        return tuple(sorted(self._lines))

    def __contains__(self, kind: object) -> bool:
        return kind in self._lines

    def is_node(self, kind: str) -> bool:
        return next(iter(self._lines[kind].values())).kind.may_be_node

    def role(self, kind: str) -> Role:
        return next(iter(self._lines[kind].values())).kind.role

    def lines(self, kind: str) -> Mapping[Line, KindDef[Any]]:
        """Every line of `kind`, oldest first."""
        return dict(sorted(self._lines[kind].items()))

    def implementations(self, contract: str) -> tuple[str, ...]:
        """The kinds that implement `contract`."""
        return tuple(
            name
            for name, compiled in sorted(self._lines.items())
            if next(iter(compiled.values())).kind.implements == contract
        )

    def definition(self, kind: str, version: SemVer) -> KindDef[Any]:
        """The line of `kind` that reads `version`; a `VersionError` says why none does."""
        lines = self._lines[kind]
        return lines[line_for(version, lines)]


def _contract_accepts(
    kind: Kind[Any], version: Version[Any, Any], lines: Mapping[str, Mapping[Line, KindDef[Any]]]
) -> Mapping[str, Mapping[str, frozenset[Line]]]:
    """What the contract line `version` implements accepts; naming a line that's no contract's is
    a mistake, reported before anything that follows from it."""
    if kind.implements is None or version.contract is None:
        return {}  # compiling the line says whether it should name one
    try:
        line = Line.parse(version.contract)
    except VersionError:
        return {}  # compiling the line says why
    where = f"{kind.name} {version.line}"
    return contract_line(where, Implements(kind.implements, line), lines).accepts
