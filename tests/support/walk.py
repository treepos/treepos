"""Building one object, and what's written inside it, as the walk does, and reading and compiling
files."""

from collections.abc import Mapping
from typing import Any

from treepos.adapters.memory_source import MemorySource
from treepos.adapters.renderer_none.renderer import NoneRenderer
from treepos.catalogue import CATALOGUE
from treepos.core.codes import Code
from treepos.core.files import FileAt, Revision
from treepos.core.outcome import Outcome
from treepos.core.paths import NodePath
from treepos.framework.built import Built
from treepos.framework.catalogue import Catalogue
from treepos.framework.holds import Holds
from treepos.phases.compile.read import read_file
from treepos.phases.compile.reading import Reading
from treepos.phases.compile.tree import compile_tree
from treepos.phases.compile.walk import build

ACME = NodePath(("acme",))  # the node a test org's file is


def built(document: object, catalogue: Catalogue = CATALOGUE) -> tuple[Built | None, list[str]]:
    """The object as built, and each finding as `at: summary`."""
    outcome = build(document, catalogue=catalogue, within=NodePath(), file_node=NodePath())
    return outcome.value, [f"{f.at}: {f.summary}" for f in outcome.findings]


def built_codes(document: object, catalogue: Catalogue = CATALOGUE) -> list[tuple[str, Code]]:
    """Each finding building the object makes, as where it is and its code: for a test of a kind,
    whose findings' wording is the compile phase's, tested there."""
    outcome = build(document, catalogue=catalogue, within=NodePath(), file_node=NodePath())
    return [(str(f.at), f.code) for f in outcome.findings]


def built_ok(document: object, catalogue: Catalogue = CATALOGUE) -> Built:
    """The object as built, which the test fails unless it builds with no findings."""
    tree, findings = built(document, catalogue)
    assert findings == []
    assert tree is not None
    return tree


def read_files(
    files: Mapping[FileAt, str],
    top: FileAt,
    *,
    catalogue: Catalogue = CATALOGUE,
    file_node: NodePath = ACME,
) -> Outcome[Built | None]:
    """`top` read as a node's file would be, its refs read from `files`, each the text at its
    place, with the `none` renderer."""
    repos: dict[str, dict[Any, dict[str, str]]] = {}
    for at, text in files.items():
        repos.setdefault(at.repo, {}).setdefault(at.revision, {})[at.path] = text
    reading = Reading(
        catalogue=catalogue,
        source=MemorySource(repos),
        renderers={"renderer/none": NoneRenderer()},
        default_renderer="renderer/none",
    )
    return read_file(top, reading, renderer="renderer/none", within=NodePath(), file_node=file_node)


def written(kind: str, handle: str | None = None, **spec: Any) -> dict[str, Any]:
    """A document of `kind`."""
    document: dict[str, Any] = {"kind": kind, "spec": spec}
    return document if handle is None else document | {"handle": handle}


def compiled(
    files: Mapping[str, Mapping[Revision, Mapping[str, str]]],
    top: FileAt,
    *,
    holds: Holds | None = None,
    catalogue: Catalogue = CATALOGUE,
) -> Outcome[Built | None]:
    """The tree whose top object is the file `top`, compiled from `files` (by repo, revision and
    path) as the catalogue's kinds read them, the shipped ones unless given; given what the top
    file `holds`, as a run gives it, a ref or a policy there is read too."""
    reading = Reading(
        catalogue, MemorySource(files), {"renderer/none": NoneRenderer()}, "renderer/none"
    )
    return compile_tree(top, reading, file_node=NodePath(), holds=holds)
