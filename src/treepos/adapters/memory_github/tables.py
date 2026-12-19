"""A reader and a writer for each object type, over one in-memory GitHub: the adapter's whole
offer."""

from collections.abc import Mapping
from typing import Any

from treepos.adapters.memory_github.mark_properties import (
    MarkPropertiesReader,
    MarkPropertiesWriter,
)
from treepos.adapters.memory_github.org_members import OrgMembersReader, OrgMembersWriter
from treepos.adapters.memory_github.organization import OrgReader, OrgWriter
from treepos.adapters.memory_github.repos import ReposReader, ReposWriter
from treepos.adapters.memory_github.rulesets import RulesetsReader, RulesetsWriter
from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.adapters.memory_github.team_access import TeamAccessReader, TeamAccessWriter
from treepos.adapters.memory_github.team_members import TeamMembersReader, TeamMembersWriter
from treepos.adapters.memory_github.teams import TeamsReader, TeamsWriter
from treepos.github.type_names import (
    MARK_PROPERTIES,
    ORG_MEMBER,
    ORGANIZATION,
    REPOSITORY,
    RULESET,
    TEAM,
    TEAM_ACCESS,
    TEAM_MEMBER,
)
from treepos.ports.github import Managed, Reader, Writer


def readers(github: MemoryGitHub, *, managed: Managed) -> Mapping[str, Reader[Any]]:
    """A reader for each object type, reading in full each repo `managed` says the tree
    manages."""
    return {
        MARK_PROPERTIES: MarkPropertiesReader(github),
        ORGANIZATION: OrgReader(github),
        REPOSITORY: ReposReader(github, lambda repo: managed(REPOSITORY, repo)),
        RULESET: RulesetsReader(github, lambda repo: managed(REPOSITORY, repo)),
        TEAM: TeamsReader(github),
        ORG_MEMBER: OrgMembersReader(github),
        TEAM_MEMBER: TeamMembersReader(github),
        TEAM_ACCESS: TeamAccessReader(github, lambda repo: managed(REPOSITORY, repo)),
    }


def writers(github: MemoryGitHub) -> Mapping[str, Writer[Any]]:
    """A writer for each object type."""
    return {
        MARK_PROPERTIES: MarkPropertiesWriter(github),
        ORGANIZATION: OrgWriter(github),
        REPOSITORY: ReposWriter(github),
        RULESET: RulesetsWriter(github),
        TEAM: TeamsWriter(github),
        ORG_MEMBER: OrgMembersWriter(github),
        TEAM_MEMBER: TeamMembersWriter(github),
        TEAM_ACCESS: TeamAccessWriter(github),
    }
