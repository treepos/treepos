"""The in-memory GitHub, loaded from a live-state file, and the readers a run observes."""

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from treepos.adapters.memory_github.live_state import LiveStateError, load
from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.adapters.memory_github.teams import TeamsReader
from treepos.github.team.type_name import TYPE_NAME as TEAM
from treepos.pipeline.errors import BootstrapError
from treepos.ports.github import Reader


def from_live_state(path: Path) -> MemoryGitHub:
    """The in-memory GitHub a live-state file holds."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise BootstrapError(f"the live state {path} can't be read: {error}") from error
    try:
        return load(text, file=str(path))
    except LiveStateError as error:
        raise BootstrapError(str(error)) from error


def readers(github: MemoryGitHub) -> Mapping[str, Reader[Any]]:
    """A reader for each object type the catalogue holds."""
    return {TEAM: TeamsReader(github)}
