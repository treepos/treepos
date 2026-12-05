"""Building one object, and what's written inside it, as the walk does, and compiling files."""

from collections.abc import Mapping
from typing import Any

from treepos.adapters.memory_source import MemorySource
from treepos.adapters.renderer_none.renderer import NoneRenderer
from treepos.catalogue import CATALOGUE
from treepos.core.files import FileAt, Revision
from treepos.core.outcome import Outcome
from treepos.core.paths import NodePath
from treepos.framework.built import Built
from treepos.framework.catalogue import Catalogue
from treepos.phases.compile.reading import Reading
from treepos.phases.compile.tree import compile_tree
from treepos.phases.compile.walk import build


def built(document: object, catalogue: Catalogue = CATALOGUE) -> tuple[Built | None, list[str]]:
    """The object as built, and each finding as `at: summary`."""
    outcome = build(document, catalogue=catalogue, within=NodePath(), file_node=NodePath())
    return outcome.value, [f"{f.at}: {f.summary}" for f in outcome.findings]


def built_ok(document: object, catalogue: Catalogue = CATALOGUE) -> Built:
    """The object as built, which the test fails unless it builds with no findings."""
    tree, findings = built(document, catalogue)
    assert findings == []
    assert tree is not None
    return tree


def written(kind: str, handle: str | None = None, **spec: Any) -> dict[str, Any]:
    """A document of `kind`."""
    document: dict[str, Any] = {"kind": kind, "spec": spec}
    return document if handle is None else document | {"handle": handle}


def compiled(
    files: Mapping[str, Mapping[Revision, Mapping[str, str]]], top: FileAt
) -> Outcome[Built | None]:
    """The tree whose top object is the file `top`, compiled from `files` (by repo, revision and
    path) as the shipped kinds read them."""
    reading = Reading(CATALOGUE, MemorySource(files), {"renderer/none": NoneRenderer()})
    return compile_tree(top, reading, file_node=NodePath())
