"""Building one object, and what's written inside it, as the walk does."""

from typing import Any

from treepos.catalogue import CATALOGUE
from treepos.core.paths import NodePath
from treepos.framework.built import Built
from treepos.framework.catalogue import Catalogue
from treepos.phases.compile.walk import build


def built(document: object, catalogue: Catalogue = CATALOGUE) -> tuple[Built | None, list[str]]:
    """The object as built, and each finding as `at: summary`."""
    outcome = build(document, catalogue=catalogue, within=NodePath(), file_node=NodePath())
    return outcome.value, [f"{f.at}: {f.summary}" for f in outcome.findings]


def written(kind: str, handle: str | None = None, **spec: Any) -> dict[str, Any]:
    """A document at version 0.1.0 of `kind`."""
    document: dict[str, Any] = {"kind": kind, "version": "0.1.0", "spec": spec}
    return document if handle is None else document | {"handle": handle}
