"""A reader and a writer for each object type, built over one transport: the adapter's whole
offer."""

from collections.abc import Mapping
from typing import Any

from treepos.adapters.github_api.githubkit_api.mark_properties import MarkPropertiesClient
from treepos.adapters.github_api.githubkit_api.org_members import OrgMembersClient
from treepos.adapters.github_api.githubkit_api.organization import OrgClient
from treepos.adapters.github_api.githubkit_api.repos import ReposClient
from treepos.adapters.github_api.githubkit_api.rulesets import RulesetsClient
from treepos.adapters.github_api.githubkit_api.team_access import TeamAccessClient
from treepos.adapters.github_api.githubkit_api.team_members import TeamMembersClient
from treepos.adapters.github_api.githubkit_api.teams import TeamsClient
from treepos.adapters.github_api.githubkit_api.transport import Transport
from treepos.adapters.github_api.mark_properties import MarkPropertiesReader, MarkPropertiesWriter
from treepos.adapters.github_api.org_members import OrgMembersReader, OrgMembersWriter
from treepos.adapters.github_api.organization import OrgReader, OrgWriter
from treepos.adapters.github_api.repos import AloneReads, ReposReader, ReposWriter
from treepos.adapters.github_api.rulesets import RulesetsReader, RulesetsWriter
from treepos.adapters.github_api.team_access import TeamAccessReader, TeamAccessWriter
from treepos.adapters.github_api.team_members import TeamMembersReader, TeamMembersWriter
from treepos.adapters.github_api.teams import TeamsReader, TeamsWriter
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


def readers(
    transport: Transport, *, managed: Managed, alone: AloneReads
) -> Mapping[str, Reader[Any]]:
    """A reader for each object type, reading in full each repo `managed` says the tree manages,
    and each repo read alone once for all of `alone`'s readers and writers."""
    repos = ReposReader(ReposClient(transport), lambda repo: managed(REPOSITORY, repo), alone)
    rulesets = RulesetsReader(
        RulesetsClient(transport),
        repos.read,
        lambda repo: managed(REPOSITORY, repo),
        lambda org: OrgClient(transport).org(org).plan,
        alone,
    )
    return {
        MARK_PROPERTIES: MarkPropertiesReader(MarkPropertiesClient(transport)),
        ORGANIZATION: OrgReader(OrgClient(transport)),
        REPOSITORY: repos,
        RULESET: rulesets,
        TEAM: TeamsReader(TeamsClient(transport)),
        ORG_MEMBER: OrgMembersReader(OrgMembersClient(transport)),
        TEAM_MEMBER: TeamMembersReader(TeamMembersClient(transport)),
        TEAM_ACCESS: TeamAccessReader(
            TeamAccessClient(transport), repos.read, lambda repo: managed(REPOSITORY, repo), alone
        ),
    }


def writers(transport: Transport, *, alone: AloneReads) -> Mapping[str, Writer[Any]]:
    """A writer for each object type, forgetting what `alone` read of a repo it writes."""
    return {
        MARK_PROPERTIES: MarkPropertiesWriter(MarkPropertiesClient(transport)),
        ORGANIZATION: OrgWriter(OrgClient(transport)),
        REPOSITORY: ReposWriter(ReposClient(transport), alone=alone),
        RULESET: RulesetsWriter(RulesetsClient(transport), alone=alone),
        TEAM: TeamsWriter(TeamsClient(transport)),
        ORG_MEMBER: OrgMembersWriter(OrgMembersClient(transport)),
        TEAM_MEMBER: TeamMembersWriter(TeamMembersClient(transport)),
        TEAM_ACCESS: TeamAccessWriter(TeamAccessClient(transport)),
    }
