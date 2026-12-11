"""A reader and a writer for each object type, over one in-memory GitHub: the adapter's whole
offer, which the catalogue's types are tested against."""

from collections.abc import Mapping
from typing import Any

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
from treepos.github.repository.model import managed
from treepos.github.repository.type_name import TYPE_NAME as REPOSITORY
from treepos.github.team.type_name import TYPE_NAME as TEAM
from treepos.github.team_member.type_name import TYPE_NAME as TEAM_MEMBER
from treepos.ports.github import Reader, Writer


def readers(github: MemoryGitHub, *, run: Run) -> Mapping[str, Reader[Any]]:
    """A reader for each object type, reading in full each repo the tree `run` plans manages."""
    return {
        MARK_PROPERTIES: MarkPropertiesReader(github),
        ORGANIZATION: OrgReader(github),
        REPOSITORY: ReposReader(github, lambda repo: managed(repo, run)),
        TEAM: TeamsReader(github),
        ORG_MEMBER: OrgMembersReader(github),
        TEAM_MEMBER: TeamMembersReader(github),
    }


def writers(github: MemoryGitHub) -> Mapping[str, Writer[Any]]:
    """A writer for each object type; only apply is given them."""
    return {
        MARK_PROPERTIES: MarkPropertiesWriter(github),
        ORGANIZATION: OrgWriter(github),
        REPOSITORY: ReposWriter(github),
        TEAM: TeamsWriter(github),
        ORG_MEMBER: OrgMembersWriter(github),
        TEAM_MEMBER: TeamMembersWriter(github),
    }
