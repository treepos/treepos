"""Team members in the in-memory GitHub, with GitHub's rules for them.

The rules are the team members contract's (tests/contracts/team_members.py): someone is added only
to a team that's there, adding sets them a plain member whatever they were, and someone not in the
org is invited to it (unverified). A membership is changed or removed only where it's there.
Someone only invited to the org is read in the team, as GitHub has them pending, so a plan
doesn't add them again, and as a plain member, since GitHub lists them by an invitation, which
holds no team role. Anyone else is read as `read_as` says, as the GitHub adapter reads them: an
org owner as a plain member, whatever the team holds them as.
"""

from collections.abc import Mapping
from dataclasses import replace
from typing import assert_never

from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.github.org_member.model import OrgMember
from treepos.github.team_member.address import address
from treepos.github.team_member.model import Role as TeamRole
from treepos.github.team_member.model import TeamMember
from treepos.github.team_member.operations import Add, Demote, Remove, TeamMemberOperation
from treepos.github.team_member.read_as import read_as
from treepos.ports.github import ReadError, WriteRefused


class TeamMembersReader:
    def __init__(self, github: MemoryGitHub) -> None:
        self._github = github

    def read(self, org: str) -> Mapping[str, TeamMember]:
        people = self._github.members(org)
        members = (
            replace(m, role=_read_as(m, people.get(m.account)))
            for m in self._github.held_team_members(org)
        )
        return {address(member): member for member in members}


class TeamMembersWriter:
    def __init__(self, github: MemoryGitHub) -> None:
        self._github = github

    def run(self, org: str, operation: TeamMemberOperation) -> None:
        try:
            teams, memberships = self._github.teams(org), self._github.team_members(org)
        except ReadError as error:
            raise WriteRefused(str(error)) from error
        if operation.team not in teams:
            raise WriteRefused(f"there's no team {operation.team}")
        team_id = teams[operation.team].id
        assert team_id is not None  # every team the store holds has one
        key = (team_id, operation.account)
        match operation:
            case Add(account=account):
                members = self._github.members(org)
                if account not in members:  # GitHub invites them to the org
                    members[account] = OrgMember(account, "member", pending=True)
                memberships[key] = "member"
            case Demote():
                _existing(memberships, key, operation)
                memberships[key] = "member"
            case Remove():
                _existing(memberships, key, operation)
                del memberships[key]
            case _:
                assert_never(operation)


def _existing(
    memberships: Mapping[tuple[int, int], object], key: tuple[int, int], operation: Demote | Remove
) -> None:
    if key not in memberships:
        raise WriteRefused(f"account {operation.account} isn't in team {operation.team}")


def _read_as(held: TeamMember, in_org: OrgMember | None) -> TeamRole:
    if in_org is not None and in_org.pending:
        return "member"  # an invitation, which holds no team role
    return read_as(held.role, owner=in_org is not None and in_org.role == "owner")
