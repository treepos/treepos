"""What GitHub makes by itself beside a team operation: an account that creates a team is made its
maintainer, so a team treepos creates holds the credential's own account until the plan demotes
or removes it.

It's made as it will be read, so an org owner is made a plain member. Whether they're an owner
is read from the org's live members, as they are before the plan runs: a plan that also changes
whether the creator is an owner expects the role they had. An App's installation signs in as no
account, so it's taken to make no one a maintainer (unverified).
"""

from collections.abc import Mapping

from treepos.github.org_member.model import OrgMember
from treepos.github.org_member.type_name import TYPE_NAME as ORG_MEMBER
from treepos.github.team.operations import CreateTeam, TeamOperation
from treepos.github.team_member.model import TeamMember
from treepos.github.team_member.read_as import read_as
from treepos.github.team_member.type_name import TYPE_NAME as TEAM_MEMBER


def alongside(
    operation: TeamOperation, account: int, live: Mapping[str, Mapping[str, object]]
) -> tuple[tuple[str, object], ...]:
    if not isinstance(operation, CreateTeam):
        return ()
    owner = any(
        isinstance(member, OrgMember) and member.account == account and member.role == "owner"
        for member in live.get(ORG_MEMBER, {}).values()
    )
    made = TeamMember(operation.team.slug, account, read_as("maintainer", owner=owner))
    return ((TEAM_MEMBER, made),)
