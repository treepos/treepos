"""A reader and a writer for each object type, built over one transport: the adapter's whole
offer, which the catalogue's types are tested against."""

from collections.abc import Mapping
from typing import Any

from treepos.adapters.github_api.githubkit_api.mark_properties import MarkPropertiesClient
from treepos.adapters.github_api.githubkit_api.org_members import OrgMembersClient
from treepos.adapters.github_api.githubkit_api.organization import OrgClient
from treepos.adapters.github_api.githubkit_api.repos import ReposClient
from treepos.adapters.github_api.githubkit_api.team_members import TeamMembersClient
from treepos.adapters.github_api.githubkit_api.teams import TeamsClient
from treepos.adapters.github_api.githubkit_api.transport import Transport
from treepos.adapters.github_api.mark_properties import MarkPropertiesReader, MarkPropertiesWriter
from treepos.adapters.github_api.org_members import OrgMembersReader, OrgMembersWriter
from treepos.adapters.github_api.organization import OrgReader, OrgWriter
from treepos.adapters.github_api.repos import AloneReads, ReposReader, ReposWriter
from treepos.adapters.github_api.team_members import TeamMembersReader, TeamMembersWriter
from treepos.adapters.github_api.teams import TeamsReader, TeamsWriter
from treepos.framework.run import Run
from treepos.github.mark_properties.type_name import TYPE_NAME as MARK_PROPERTIES
from treepos.github.org_member.type_name import TYPE_NAME as ORG_MEMBER
from treepos.github.organization.type_name import TYPE_NAME as ORGANIZATION
from treepos.github.repository.model import managed
from treepos.github.repository.type_name import TYPE_NAME as REPOSITORY
from treepos.github.team.type_name import TYPE_NAME as TEAM
from treepos.github.team_member.type_name import TYPE_NAME as TEAM_MEMBER
from treepos.ports.github import Reader, Writer


def readers(transport: Transport, *, run: Run, alone: AloneReads) -> Mapping[str, Reader[Any]]:
    """A reader for each object type, reading in full each repo the tree `run` plans manages, and
    each repo read alone once for all of `alone`'s readers and writers."""
    return {
        MARK_PROPERTIES: MarkPropertiesReader(MarkPropertiesClient(transport)),
        ORGANIZATION: OrgReader(OrgClient(transport)),
        REPOSITORY: ReposReader(ReposClient(transport), lambda repo: managed(repo, run), alone),
        TEAM: TeamsReader(TeamsClient(transport)),
        ORG_MEMBER: OrgMembersReader(OrgMembersClient(transport)),
        TEAM_MEMBER: TeamMembersReader(TeamMembersClient(transport)),
    }


def writers(transport: Transport, *, alone: AloneReads) -> Mapping[str, Writer[Any]]:
    """A writer for each object type, forgetting what `alone` read of a repo it writes."""
    return {
        MARK_PROPERTIES: MarkPropertiesWriter(MarkPropertiesClient(transport)),
        ORGANIZATION: OrgWriter(OrgClient(transport)),
        REPOSITORY: ReposWriter(ReposClient(transport), alone=alone),
        TEAM: TeamsWriter(TeamsClient(transport)),
        ORG_MEMBER: OrgMembersWriter(OrgMembersClient(transport)),
        TEAM_MEMBER: TeamMembersWriter(TeamMembersClient(transport)),
    }
