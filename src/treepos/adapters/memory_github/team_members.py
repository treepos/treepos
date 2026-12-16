"""Team members in the in-memory GitHub, with GitHub's rules for them.

The rules are the team members contract's (tests/contracts/team_members.py): someone is added only
to a team that's there, adding sets them a plain member whatever they were, and someone not in the
org is invited to it (unverified). Making someone a plain member is the same call, so it adds
someone not in the team, and removing someone not in it leaves it as it was (unverified).
Someone only invited to the org is read in the team, as GitHub has them pending. An org owner is
listed in the role they're held in, marked as an owner, as the GitHub adapter lists them.
"""

from collections.abc import Mapping
from dataclasses import replace
from typing import assert_never

from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.github.org_member.model import OrgMember
from treepos.github.team_member.address import address
from treepos.github.team_member.model import TeamMember
from treepos.github.team_member.operations import Add, Demote, Remove, TeamMemberOperation
from treepos.ports.github import ReadError, WriteRefused


class TeamMembersReader:
    def __init__(self, github: MemoryGitHub) -> None:
        self._github = github

    def read(self, org: str) -> Mapping[str, TeamMember]:
        people = self._github.members(org)
        members = (_read_as(m, people.get(m.account)) for m in self._github.held_team_members(org))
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
            case Add(account=account) | Demote(account=account):
                members = self._github.members(org)
                if account not in members:  # GitHub invites them to the org
                    members[account] = OrgMember(account, "member", pending=True)
                memberships[key] = "member"
            case Remove():
                memberships.pop(key, None)
            case _:
                assert_never(operation)


def _read_as(held: TeamMember, in_org: OrgMember | None) -> TeamMember:
    if in_org is not None and in_org.pending:
        return TeamMember(held.team, held.account, pending=True)
    return replace(held, org_owner=in_org is not None and in_org.role == "owner")
