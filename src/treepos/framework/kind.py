"""How a kind is declared: its role, its spec, and its parts for each phase.

A kind's spec is its fields and defaults, as a frozen pydantic model, and its logic is written
against it. Config has no version of its own: the release that reads it is its version.
"""

from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from typing import Any

from treepos.framework.envelope import Envelope
from treepos.framework.parts import Parts
from treepos.framework.spec import Spec


class Role(Enum):
    """What a kind is in the tree, which decides whether it needs a handle."""

    OBJECT = "object"  # a repository, a team: has an identity in the tree
    REF = "ref"  # brings in what's written elsewhere
    ENTRY = "entry"  # a named thing in a list, identified by its key
    VALUE = "value"  # a value with no identity, such as an implementation of a member source
    CONTRACT = "contract"  # an interface: what its implementations share, never written itself
    PASS_THROUGH = "pass_through"  # stands in place of its child, such as a policy around it

    @property
    def needs_handle(self) -> bool:
        return self in (Role.OBJECT, Role.REF, Role.PASS_THROUGH)


def _as_written(key: str) -> str:
    return key


@dataclass(frozen=True, kw_only=True)
class Kind[M: Spec](Parts):
    """A kind: its name, its role, its spec, and its parts for each phase."""

    name: str
    role: Role
    spec: type[M]
    node: bool = False  # whether it's a node of the tree, holding children, as an org is
    # For a kind that's a node only sometimes, as a repository's config is: whether one is, by
    # its spec. One a ref brings in from a file of its own is a node whatever it holds.
    node_when: Callable[[Any], bool] | None = None
    # For an entry, and only an entry: its key, from its spec, as its file writes it, and how its
    # kind compares keys, as GitHub compares the names they are, two keys being one where
    # `compared` gives one value.
    key: Callable[[Any], str] | None = None
    compared: Callable[[str], str] = _as_written

    @property
    def may_be_node(self) -> bool:
        """Whether one of it is ever a node, so a field holding it holds nodes."""
        return self.node or self.node_when is not None

    @property
    def implements(self) -> str | None:
        """The contract an implementation fills, named before its `/`: `revision/branch`."""
        return self.name.split("/")[0] if "/" in self.name else None


@dataclass(frozen=True, kw_only=True)
class KindDef[M: Spec]:
    """A kind, compiled: what the phases read."""

    kind: Kind[M]
    envelope: type[Envelope]

    @property
    def name(self) -> str:
        return self.kind.name

    @property
    def spec(self) -> type[M]:
        return self.kind.spec
