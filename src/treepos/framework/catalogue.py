"""The catalogue: every kind, compiled and checked once when it's built.

It's the one holder the phases read definitions from. It's immutable, and a test builds its own
from whichever kinds it needs.
"""

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from treepos.framework.compile import compile_kind
from treepos.framework.errors import DefinitionError
from treepos.framework.held_kinds import check_held_kinds
from treepos.framework.interfaces import check_interfaces
from treepos.framework.kind import Kind, KindDef, Role
from treepos.framework.node_fields import check_node_fields

_KIND_NAME = re.compile(r"[a-z]+(_[a-z]+)*(/[a-z]+(_[a-z]+)*)?")


@dataclass(frozen=True)
class Catalogue:
    _kinds: Mapping[str, KindDef[Any]]

    @classmethod
    def build(cls, kinds: Iterable[Kind[Any]]) -> Catalogue:
        """Compile every kind; a kind declared wrongly is a `DefinitionError`."""
        compiled: dict[str, KindDef[Any]] = {}
        for kind in kinds:
            if not _KIND_NAME.fullmatch(kind.name):
                raise DefinitionError(
                    f"{kind.name!r} isn't a kind name, such as member_source/list"
                )
            if kind.name in compiled:
                raise DefinitionError(f"{kind.name} is declared twice")
            if (kind.role is Role.ENTRY) != (kind.key is not None):
                raise DefinitionError(f"{kind.name}: an entry has a key, and nothing else does")
            compiled[kind.name] = compile_kind(kind)
        check_held_kinds(compiled)
        check_interfaces(compiled)
        check_node_fields(compiled)
        return cls(compiled)

    @property
    def kinds(self) -> tuple[str, ...]:
        return tuple(sorted(self._kinds))

    def __contains__(self, kind: object) -> bool:
        return kind in self._kinds

    def is_node(self, kind: str) -> bool:
        return self._kinds[kind].kind.may_be_node

    def role(self, kind: str) -> Role:
        return self._kinds[kind].kind.role

    def implementations(self, contract: str) -> tuple[str, ...]:
        """The kinds that implement `contract`."""
        return tuple(
            name for name, each in sorted(self._kinds.items()) if each.kind.implements == contract
        )

    def definition(self, kind: str) -> KindDef[Any]:
        return self._kinds[kind]
