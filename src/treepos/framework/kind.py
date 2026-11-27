"""How a kind is declared: its role, its model, and its versions.

A kind's versions are its form: each line's spec, with that line's fields and defaults, and a
converter to the kind's model. Its logic is written once, against the model, so no phase ever
sees which version a file was written in.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from treepos.core.versions import Line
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


@dataclass(frozen=True, kw_only=True)
class Version[S: Spec, M: Spec]:
    """One line of a kind: its spec, and how a spec becomes the kind's model.

    `to_model` may be left out only when the spec is the model itself.
    """

    line: str
    spec: type[S]
    to_model: Callable[[S], M] | None = None
    accepts: Mapping[str, Mapping[str, tuple[str, ...]]] = field(
        default_factory=dict[str, Mapping[str, tuple[str, ...]]]
    )
    """For each field of the spec that holds objects, by its path (`teams`, `github.members`), the
    lines of each kind it holds that this version accepts there."""
    contract: str | None = None
    """For an implementation (`<contract>/<name>`), the contract line this version implements."""


@dataclass(frozen=True, kw_only=True)
class Kind[M: Spec](Parts):
    """A kind: its name, its role, its model, its versions, and its parts for each phase."""

    name: str
    role: Role
    model: type[M]
    versions: tuple[Version[Any, M], ...]
    node: bool = False  # whether it's a node of the tree, holding children, as an org is
    # For a kind that's a node only sometimes, as a repository's config is: whether one is, by
    # its spec. One a ref brings in from a file of its own is a node whatever it holds.
    node_when: Callable[[Any], bool] | None = None

    @property
    def may_be_node(self) -> bool:
        """Whether one of it is ever a node, so a field holding it holds nodes."""
        return self.node or self.node_when is not None

    @property
    def implements(self) -> str | None:
        """The contract an implementation fills, named before its `/`: `revision/branch`."""
        return self.name.split("/")[0] if "/" in self.name else None


@dataclass(frozen=True)
class Implements:
    """The contract line one line of an implementation implements."""

    kind: str
    line: Line


@dataclass(frozen=True, kw_only=True)
class KindDef[M: Spec]:
    """One line of one kind, compiled: what the phases read."""

    kind: Kind[M]
    line: Line
    spec: type[Spec]
    envelope: type[Envelope]
    to_model: Callable[[Any], M]
    accepts: Mapping[str, Mapping[str, frozenset[Line]]]  # by field, then by kind
    contract: Implements | None = None

    @property
    def name(self) -> str:
        return self.kind.name
