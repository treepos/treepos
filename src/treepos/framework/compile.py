"""Compiling one line of a kind: the rules every kind's versions share, applied once."""

from collections.abc import Callable, Mapping
from typing import Any

from treepos.core.versions import Line, VersionError
from treepos.framework.envelope import envelope_for
from treepos.framework.errors import DefinitionError
from treepos.framework.holds import held_kinds
from treepos.framework.kind import Implements, Kind, KindDef, Role, Version
from treepos.framework.spec import STRICT, Spec


def compile_kind[M: Spec](kind: Kind[M], version: Version[Any, M]) -> KindDef[M]:
    """One line of `kind`, checked and compiled; a mistake is a `DefinitionError`."""
    line = _line(kind.name, version.line)
    where = f"{kind.name} {line}"
    _check_strict(where, version.spec, kind.model)
    to_model = _to_model(where, kind, version)
    if kind.node and not kind.role.needs_handle:
        raise DefinitionError(f"{kind.name}: a node is named by its handle, which its role lacks")
    if kind.role is Role.REF and kind.locate is None:
        raise DefinitionError(f"{kind.name}: a ref says where it points, with a locate part")
    if kind.role is not Role.REF and kind.locate is not None:
        raise DefinitionError(f"{kind.name}: only a ref locates, and its role isn't REF")
    accepts = _accepts(where, kind, version)
    contract = _contract(where, kind, version)
    envelope = envelope_for(
        f"{_title(kind.name)}{line.major}_{line.minor}",
        version.spec,
        needs_handle=kind.role.needs_handle,
    )
    return KindDef(
        kind=kind,
        line=line,
        spec=version.spec,
        envelope=envelope,
        to_model=to_model,
        accepts=accepts,
        contract=contract,
    )


def _line(name: str, text: str) -> Line:
    try:
        return Line.parse(text)
    except VersionError as error:
        raise DefinitionError(f"{name}: {error}") from error


def _check_strict(where: str, *models: type[Spec]) -> None:
    for model in models:
        if any(model.model_config.get(key) != value for key, value in STRICT.items()):
            raise DefinitionError(f"{where}: {model.__name__} loosens Spec's config")


def _to_model[M: Spec](where: str, kind: Kind[M], version: Version[Any, M]) -> Callable[[Any], M]:
    if version.to_model is not None:
        return version.to_model
    if kind.role is Role.CONTRACT:
        return _same  # a contract is never written, so nothing is ever converted
    if version.spec is not kind.model:
        raise DefinitionError(f"{where}: its spec isn't the kind's model, so it needs a to_model")
    return _same


def _accepts(
    where: str, kind: Kind[Any], version: Version[Any, Any]
) -> Mapping[str, frozenset[Line]]:
    held = held_kinds(kind.model)
    if frozenset(version.accepts) != held:
        named, holds = sorted(version.accepts), sorted(held)
        raise DefinitionError(f"{where}: accepts {named}, but its model holds {holds}")
    if empty := sorted(k for k, lines in version.accepts.items() if not lines):
        raise DefinitionError(f"{where}: accepts no lines of {', '.join(empty)}")
    try:
        return {k: frozenset(map(Line.parse, lines)) for k, lines in version.accepts.items()}
    except VersionError as error:
        raise DefinitionError(f"{where}: {error}") from error


def _contract(where: str, kind: Kind[Any], version: Version[Any, Any]) -> Implements | None:
    contract = kind.implements
    if contract is None:
        if version.contract is not None:
            raise DefinitionError(f"{where}: names a contract line, but implements no contract")
        return None
    if kind.role is Role.CONTRACT:
        raise DefinitionError(f"{kind.name}: a contract's name has no /, as it implements none")
    if version.contract is None:
        raise DefinitionError(f"{where}: says which line of {contract} it implements")
    return Implements(contract, _line(kind.name, version.contract))


def _same[T](spec: T) -> T:
    return spec


def _title(name: str) -> str:
    return "".join(part.title() for part in name.replace("/", "_").split("_"))
