"""The catalogue: every kind's compiled lines, checked once when it's built.

It's the one holder the phases read definitions from. It's immutable, and a test builds its own
from whichever kinds it needs.
"""

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from treepos.core.versions import Line, SemVer, line_for
from treepos.framework.compile import compile_kind
from treepos.framework.errors import DefinitionError
from treepos.framework.kind import Kind, KindDef

_KIND_NAME = re.compile(r"[a-z]+(_[a-z]+)*(/[a-z]+(_[a-z]+)*)?")


@dataclass(frozen=True)
class Catalogue:
    _lines: Mapping[str, Mapping[Line, KindDef[Any]]]

    @classmethod
    def build(cls, kinds: Iterable[Kind[Any]]) -> Catalogue:
        """Compile every kind's lines; a kind declared wrongly is a `DefinitionError`."""
        lines: dict[str, dict[Line, KindDef[Any]]] = {}
        for kind in kinds:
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
                definition = compile_kind(kind, version)
                if definition.line in compiled:
                    raise DefinitionError(f"{kind.name} {definition.line} is declared twice")
                compiled[definition.line] = definition
        for compiled in lines.values():
            for definition in compiled.values():
                _check_accepts(definition, lines)
        return cls(lines)

    @property
    def kinds(self) -> tuple[str, ...]:
        return tuple(sorted(self._lines))

    def __contains__(self, kind: object) -> bool:
        return kind in self._lines

    def definition(self, kind: str, version: SemVer) -> KindDef[Any]:
        """The line of `kind` that reads `version`; a `VersionError` says why none does."""
        lines = self._lines[kind]
        return lines[line_for(version, lines)]


def _check_accepts(definition: KindDef[Any], lines: Mapping[str, Mapping[Line, Any]]) -> None:
    holder = f"{definition.name} {definition.line}"
    for held, accepted in definition.accepts.items():
        if held not in lines:
            raise DefinitionError(f"{holder} accepts {held}, which is no kind")
        if missing := sorted(accepted - set(lines[held])):
            listed = ", ".join(map(str, missing))
            raise DefinitionError(f"{holder} accepts {held} {listed}, which {held} doesn't declare")
