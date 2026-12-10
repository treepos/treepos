"""The in-memory GitHub, loaded from a live-state file, and the readers and writers it's used by.

A live-state file's snapshot is the SHA-256 of its bytes, so a plan made from the file can be
applied to it, and to no other.
"""

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from treepos.adapters.memory_github.live_state import LiveStateError, dump, load
from treepos.adapters.memory_github.mark_properties import (
    MarkPropertiesReader,
    MarkPropertiesWriter,
)
from treepos.adapters.memory_github.org_members import OrgMembersReader, OrgMembersWriter
from treepos.adapters.memory_github.organization import OrgReader, OrgWriter
from treepos.adapters.memory_github.repos import ReposReader, ReposWriter
from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.adapters.memory_github.team_members import TeamMembersReader, TeamMembersWriter
from treepos.adapters.memory_github.teams import TeamsReader, TeamsWriter
from treepos.framework.run import Run
from treepos.github.mark_properties.type_name import TYPE_NAME as MARK_PROPERTIES
from treepos.github.org_member.type_name import TYPE_NAME as ORG_MEMBER
from treepos.github.organization.type_name import TYPE_NAME as ORGANIZATION
from treepos.github.repository.type_name import TYPE_NAME as REPOSITORY
from treepos.github.team.type_name import TYPE_NAME as TEAM
from treepos.github.team_member.type_name import TYPE_NAME as TEAM_MEMBER
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.tree_repos import tree_repos
from treepos.ports.github import Reader, Writer


@dataclass(frozen=True)
class LiveState:
    github: MemoryGitHub
    snapshot: str  # `sha256:` and the file's digest


def from_live_state(path: Path) -> LiveState:
    """The in-memory GitHub a live-state file holds, and the file's snapshot."""
    try:
        data = path.read_bytes()
        text = data.decode("utf-8")
    except FileNotFoundError as error:
        raise BootstrapError(f"there's no live state at {path}") from error
    except (OSError, UnicodeDecodeError) as error:
        raise BootstrapError(f"the live state {path} can't be read: {error}") from error
    try:
        github = load(text, file=str(path))
    except LiveStateError as error:
        raise BootstrapError(str(error)) from error
    return LiveState(github, f"sha256:{hashlib.sha256(data).hexdigest()}")


def write_back(github: MemoryGitHub, path: Path) -> None:
    """`github`'s state written over the live-state file it was loaded from, all at once: a
    write that fails leaves the file as it was."""
    partial = path.with_name(f".{path.name}.writing")
    try:
        partial.write_bytes(dump(github).encode("utf-8"))
        partial.replace(path)
    except OSError as error:
        partial.unlink(missing_ok=True)
        raise BootstrapError(f"the live state {path} can't be written: {error}") from error


def readers(github: MemoryGitHub, run: Run) -> Mapping[str, Reader[Any]]:
    """A reader for each object type the catalogue holds, its repos as the tree `run` plans reads
    them."""
    return {
        MARK_PROPERTIES: MarkPropertiesReader(github),
        ORGANIZATION: OrgReader(github),
        REPOSITORY: tree_repos(lambda full: ReposReader(github, full), run),
        TEAM: TeamsReader(github),
        ORG_MEMBER: OrgMembersReader(github),
        TEAM_MEMBER: TeamMembersReader(github),
    }


def writers(github: MemoryGitHub) -> Mapping[str, Writer[Any]]:
    """A writer for each object type the catalogue holds; only apply is given them."""
    return {
        MARK_PROPERTIES: MarkPropertiesWriter(github),
        ORGANIZATION: OrgWriter(github),
        REPOSITORY: ReposWriter(github),
        TEAM: TeamsWriter(github),
        ORG_MEMBER: OrgMembersWriter(github),
        TEAM_MEMBER: TeamMembersWriter(github),
    }
