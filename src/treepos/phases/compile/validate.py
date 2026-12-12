"""Validate one object: its envelope, and its spec against its kind's.

The result is the object placed in the tree with its kind's spec. A value a list holds already is
a warning, and the list reads it once; every other problem is an error, and places nothing.
"""

from collections.abc import Mapping
from typing import Any, cast

from pydantic import ValidationError
from pydantic_core import ErrorDetails

from treepos.core.codes import Code
from treepos.core.findings import Finding
from treepos.core.outcome import Outcome
from treepos.core.paths import FieldPath, NodePath
from treepos.framework.catalogue import Catalogue
from treepos.framework.kind import KindDef, Role
from treepos.framework.placed import Placed
from treepos.framework.sets import READ_ONCE, WRITTEN_AGAIN, WRITTEN_TWICE
from treepos.phases.compile.wording import wording


def validate(
    document: object, *, catalogue: Catalogue, node: NodePath
) -> Outcome[Placed[Any] | None]:
    """`document` as an object of its kind, or the findings that say why it isn't one."""

    def invalid(problem: str, *at: str | int) -> Outcome[Placed[Any] | None]:
        finding = Finding(Code.SCHEMA_INVALID, node, {"problem": problem}, FieldPath(at))
        return Outcome(None, (finding,))

    if not isinstance(document, Mapping):
        return invalid("an object needs kind and spec, and this is no mapping")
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
    definition = catalogue.definition(kind)
    repeated: list[ErrorDetails] = []
    try:
        envelope = definition.envelope.model_validate(fields)
    except ValidationError as error:
        problems = error.errors()
        repeated = [p for p in problems if p["type"] == WRITTEN_AGAIN]
        if len(repeated) < len(problems):
            return Outcome(None, tuple(_findings(problems, definition, node)))
        try:  # what a repeat hid, such as a list too long with each value once, is checked now
            envelope = definition.envelope.model_validate(fields, context=READ_ONCE)
        except ValidationError as hidden:
            return Outcome(None, tuple(_findings([*hidden.errors(), *repeated], definition, node)))
    return Outcome(
        Placed(
            definition=definition,
            handle=envelope.handle,
            description=envelope.description,
            spec=envelope.spec,
        ),
        tuple(_findings(repeated, definition, node)),
    )


def _findings(
    problems: list[ErrorDetails], definition: KindDef[Any], node: NodePath
) -> list[Finding]:
    found: list[Finding] = []
    for problem in problems:
        at = FieldPath(tuple(problem["loc"]))
        if problem["type"] == WRITTEN_AGAIN:
            params = {"values": problem.get("ctx", {})["values"]}
            found.append(Finding(Code.VALUE_REPEATED, node, params, at))
        elif problem["type"] == WRITTEN_TWICE:
            found.append(Finding(Code.DUPLICATE_ENTRY, node, {"problem": problem["msg"]}, at))
        elif problem["type"] == "extra_forbidden":
            params = {"kind": definition.name}
            found.append(Finding(Code.UNKNOWN_FIELD, node, params, at))
        else:
            # A config's words; a rule's own message, a ValueError's; pydantic's otherwise.
            message = wording(problem) or str(problem.get("ctx", {}).get("error", ""))
            message = message or problem["msg"]
            params = {"problem": message}
            found.append(Finding(Code.SCHEMA_INVALID, node, params, at))
    return found
