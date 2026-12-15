"""The in-memory GitHub, loaded from a live-state file, and read for the tree a run plans.

A live-state file is YAML as the none renderer reads and writes it.
"""

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from treepos.adapters.memory_github import live_file, tables
from treepos.adapters.memory_github.live_file import LiveState
from treepos.adapters.memory_github.live_state import LiveStateError, dump
from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.adapters.renderer_none.emit import emit
from treepos.adapters.renderer_none.parse import parse
from treepos.framework.run import Run
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.managed import as_read, managed_by
from treepos.ports.github import Reader


def from_live_state(path: Path) -> LiveState:
    """The in-memory GitHub a live-state file holds, and the file's snapshot."""
    try:
        return live_file.read(path, parse=parse)
    except LiveStateError as error:
        raise BootstrapError(str(error)) from error


def write_back(github: MemoryGitHub, path: Path) -> None:
    """`github`'s state written over the live-state file it was loaded from, all at once: a
    write that fails leaves the file as it was."""
    try:
        live_file.write(github, path, emit=emit)
    except LiveStateError as error:
        raise BootstrapError(str(error)) from error


def written(github: MemoryGitHub) -> str:
    """`github`'s state as a live-state file holds it, so a change to it can be seen."""
    return dump(github, emit=emit)


def readers(github: MemoryGitHub, run: Run) -> Mapping[str, Reader[Any]]:
    """The in-memory GitHub's readers, its repos as the tree `run` plans reads them."""
    return as_read(tables.readers(github, managed=managed_by(run)))
