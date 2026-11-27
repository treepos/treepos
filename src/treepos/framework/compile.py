"""Compiling one line of a kind: the rules every kind's versions share, applied once."""

from collections.abc import Callable, Mapping
from typing import Any

from treepos.core.versions import Line, VersionError
from treepos.framework.envelope import envelope_for
from treepos.framework.errors import DefinitionError
from treepos.framework.holds import holding_fields
from treepos.framework.kind import Implements, Kind, KindDef, Role, Version
from treepos.framework.spec import STRICT, Spec

type Accepts = Mapping[str, Mapping[str, frozenset[Line]]]  # by field, then by kind


def compile_kind[M: Spec](
    kind: Kind[M], version: Version[Any, M], *, inherited: Accepts | None = None
) -> KindDef[M]:
    """One line of `kind`, checked and compiled; a mistake is a `DefinitionError`. `inherited` is
    what the contract line an implementation implements accepts, in the contract's fields."""
    line = _line(kind.name, version.line)
    where = f"{kind.name} {line}"
    _check_strict(where, version.spec, kind.model)
    to_model = _to_model(where, kind, version)
    if kind.node and kind.node_when is not None:
        raise DefinitionError(f"{kind.name}: a kind always a node needs no node_when")
    if kind.may_be_node and not kind.role.needs_handle:
        raise DefinitionError(f"{kind.name}: a node is named by its handle, which its role lacks")
    if kind.role is Role.REF and kind.locate is None:
        raise DefinitionError(f"{kind.name}: a ref says where it points, with a locate part")
    if kind.role is not Role.REF and kind.locate is not None:
        raise DefinitionError(f"{kind.name}: only a ref locates, and its role isn't REF")
    contract = _contract(where, kind, version)
    accepts = _accepts(where, version, inherited or {})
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


def _accepts(where: str, version: Version[Any, Any], inherited: Accepts) -> Accepts:
    """What each field of the version's own spec accepts: its objects are written in the spec,
    whatever the kind's model holds. A field its contract defines accepts what the contract's line
    does, stated there once, so the implementation never says it again."""
    if restated := sorted(set(version.accepts) & set(inherited)):
        raise DefinitionError(
            f"{where}: {', '.join(restated)} is its contract's, which says what it accepts"
        )
    holding = holding_fields(version.spec)
    for path, kinds in inherited.items():
        if path not in holding or set(holding[path].kinds) != set(kinds):
            raise DefinitionError(f"{where}: {path} holds what its contract's {path} does")
    fields = {p: h for p, h in holding.items() if p not in inherited}
    if set(version.accepts) != set(fields):
        named, holding = sorted(version.accepts), sorted(fields)
        raise DefinitionError(
            f"{where}: accepts for {named}, but its spec's fields holding objects are {holding}"
        )
    accepts: dict[str, Mapping[str, frozenset[Line]]] = dict(inherited)
    for path, holds in fields.items():
        accepted = version.accepts[path]
        if set(accepted) != set(holds.kinds):
            named, held = sorted(accepted), sorted(holds.kinds)
            raise DefinitionError(f"{where}: {path} accepts {named}, but holds {held}")
        if empty := sorted(k for k, lines in accepted.items() if not lines):
            raise DefinitionError(f"{where}: {path} accepts no lines of {', '.join(empty)}")
        try:
            accepts[path] = {k: frozenset(map(Line.parse, ls)) for k, ls in accepted.items()}
        except VersionError as error:
            raise DefinitionError(f"{where}: {error}") from error
    return accepts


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
