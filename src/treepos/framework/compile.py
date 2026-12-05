"""Compiling one kind: the rules every kind shares, applied once."""

from treepos.framework.envelope import envelope_for
from treepos.framework.errors import DefinitionError
from treepos.framework.holds import holding_fields
from treepos.framework.kind import Kind, KindDef, Role
from treepos.framework.spec import STRICT, Spec


def compile_kind[M: Spec](kind: Kind[M]) -> KindDef[M]:
    """`kind`, checked and compiled; a mistake is a `DefinitionError`."""
    if any(kind.spec.model_config.get(key) != value for key, value in STRICT.items()):
        raise DefinitionError(f"{kind.name}: {kind.spec.__name__} loosens Spec's config")
    if kind.node and kind.node_when is not None:
        raise DefinitionError(f"{kind.name}: a kind always a node needs no node_when")
    if kind.may_be_node and not kind.role.needs_handle:
        raise DefinitionError(f"{kind.name}: a node is named by its handle, which its role lacks")
    if kind.role is Role.REF and kind.locate is None:
        raise DefinitionError(f"{kind.name}: a ref says where it points, with a locate part")
    if kind.role is not Role.REF and kind.locate is not None:
        raise DefinitionError(f"{kind.name}: only a ref locates, and its role isn't REF")
    if kind.role is Role.CONTRACT and kind.implements is not None:
        raise DefinitionError(f"{kind.name}: a contract's name has no /, as it implements none")
    holding_fields(kind.spec)  # what it holds, read once here so a mistake in it is refused
    envelope = envelope_for(_title(kind.name), kind.spec, needs_handle=kind.role.needs_handle)
    return KindDef(kind=kind, envelope=envelope)


def _title(name: str) -> str:
    return "".join(part.title() for part in name.replace("/", "_").split("_"))
