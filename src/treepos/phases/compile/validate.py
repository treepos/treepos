"""Validate one object: its envelope, its version, and its spec against that version's schema.

The result is the object placed in the tree with the kind's model, so everything after this step
reads the model and never the version it was written in.
"""

from collections.abc import Mapping
from typing import Any, cast

from pydantic import ValidationError

from treepos.core.codes import Code
from treepos.core.findings import Finding
from treepos.core.outcome import Outcome
from treepos.core.paths import FieldPath, NodePath
from treepos.core.versions import SemVer, VersionError
from treepos.framework.catalogue import Catalogue
from treepos.framework.errors import DefinitionError
from treepos.framework.kind import KindDef, Role
from treepos.framework.placed import Placed


def validate(
    document: object, *, catalogue: Catalogue, node: NodePath
) -> Outcome[Placed[Any] | None]:
    """`document` as an object of its kind, or the findings that say why it isn't one."""

    def invalid(problem: str, *at: str | int) -> Outcome[Placed[Any] | None]:
        finding = Finding(Code.SCHEMA_INVALID, node, {"problem": problem}, FieldPath(at))
        return Outcome(None, (finding,))

    if not isinstance(document, Mapping):
        return invalid("an object needs kind, version and spec, and this is no mapping")
    fields = cast(Mapping[str, object], document)
    kind = fields.get("kind")
    if not isinstance(kind, str):
        return invalid("kind is required, as a string", "kind")
    if kind not in catalogue:
        known = ", ".join(catalogue.kinds) or "none yet"
        return invalid(f"{kind!r} isn't a kind this engine knows; it knows {known}", "kind")
    if catalogue.role(kind) is Role.CONTRACT:
        options = ", ".join(catalogue.implementations(kind))
        return invalid(f"{kind} is an interface: write one of {options}", "kind")
    try:
        version = SemVer.parse(fields.get("version"))
        definition = catalogue.definition(kind, version)
    except VersionError as error:
        return invalid(f"{kind}: {error}", "version")

    try:
        envelope = definition.envelope.model_validate(fields)
    except ValidationError as error:
        return Outcome(None, tuple(_findings(error, definition, node)))
    try:
        model = definition.to_model(envelope.spec)
    except Exception as error:
        where = f"{definition.name} {definition.line}"
        raise DefinitionError(f"{where}: to_model failed on a valid spec") from error
    return Outcome(
        Placed(
            definition=definition,
            version=version,
            handle=envelope.handle,
            description=envelope.description,
            spec=model,
        )
    )


# Pydantic's wording where it reads poorly in a config error; a ValueError's own message otherwise.
_MESSAGES = {"missing": "is required"}


def _findings(error: ValidationError, definition: KindDef[Any], node: NodePath) -> list[Finding]:
    found: list[Finding] = []
    for problem in error.errors():
        at = FieldPath(tuple(problem["loc"]))
        if problem["type"] == "duplicate_entry":
            found.append(Finding(Code.DUPLICATE_ENTRY, node, {"problem": problem["msg"]}, at))
        elif problem["type"] == "extra_forbidden":
            params = {"kind": definition.name, "line": str(definition.line)}
            found.append(Finding(Code.UNKNOWN_FIELD, node, params, at))
        else:
            message = _MESSAGES.get(problem["type"]) or str(problem.get("ctx", {}).get("error", ""))
            message = message or problem["msg"]
            params = {"problem": message}
            found.append(Finding(Code.SCHEMA_INVALID, node, params, at))
    return found
