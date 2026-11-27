"""Team members over GitHub's API: each team's direct members read into the model, and each
operation written.

GitHub lists a team's members with its child teams' too, each saying whether it's in the team only
through a child, and in what role; a team whose list doesn't say isn't read, a `ReadError`, since
treepos can't tell who's in it directly. An org owner is a maintainer of every team as GitHub lists
them, so is read as the plain member treepos makes everyone, as no write could change it
(unverified). Someone invited to the org with the team is in it, pending, as a plain member,
unless they're listed already. Invitees are named by login, looked up for their IDs. The reader
reads what its token may see, as the teams and org members readers do: an owner it can't see is
read as a maintainer. Any call failing is a `ReadError`, never a team with no members.

GitHub names a member by login, so the login is looked up from the ID first. Adding someone and
making a maintainer a plain member are one call, which sets them a plain member, and adds anyone
not in the team: so a maintainer is made plain, or a member removed, only where GitHub has them
in the team, as the contract says. A write GitHub refuses, or whose answer never came, is a
`WriteRefused` naming the membership.
"""

from collections.abc import Callable, Mapping
from typing import assert_never

from treepos.adapters.github_api.api import ApiError, TeamMembersApi
from treepos.github.team_member.address import address
from treepos.github.team_member.model import ROLES, TeamMember
from treepos.github.team_member.operations import Add, Demote, Remove, TeamMemberOperation
from treepos.ports.github import ReadError, WriteRefused


class TeamMembersReader:
    def __init__(self, api: TeamMembersApi) -> None:
        self._api = api

    def read(self, org: str) -> Mapping[str, TeamMember]:
        try:
            owners = frozenset(self._api.members(org, role="admin"))
            members = [
                member
                for team in self._api.teams(org)
                for member in self._team(org, team.slug, owners)
            ]
        except ApiError as error:
            raise ReadError(f"{org}'s team members can't be read: {error}") from error
        return {address(member): member for member in members}

    def _team(self, org: str, slug: str, owners: frozenset[int]) -> list[TeamMember]:
        listed: dict[int, TeamMember] = {}
        for each in self._api.team_members(org, slug):
            if each.inherited is None or each.role not in ROLES:
                raise ReadError(f"GitHub doesn't say who's in {org}'s team {slug} directly")
            if not each.inherited:
                role = "member" if each.account in owners or each.role == "member" else "maintainer"
                listed[each.account] = TeamMember(slug, each.account, role)
        for invited in self._api.team_invitations(org, slug):
            if invited.login is not None:
                account = self._api.account_id(invited.login)
                listed.setdefault(account, TeamMember(slug, account))
        return list(listed.values())


class TeamMembersWriter:
    def __init__(self, api: TeamMembersApi) -> None:
        self._api = api

    def run(self, org: str, operation: TeamMemberOperation) -> None:
        team, login = operation.team, self._login(org, operation)
        if not isinstance(operation, Add):
            state = self._read(
                org, operation, lambda: self._api.team_membership_state(org, team, login)
            )
            if state is None:
                raise WriteRefused(f"account {operation.account} isn't in {org}'s team {team}")
        match operation:
            case Add() | Demote():
                self._write(org, operation, lambda: self._api.set_team_membership(org, team, login))
            case Remove():
                self._write(
                    org, operation, lambda: self._api.remove_team_membership(org, team, login)
                )
            case _:
                assert_never(operation)

    def _login(self, org: str, operation: TeamMemberOperation) -> str:
        try:
            return self._api.login(operation.account)
        except ApiError as error:
            raise WriteRefused(
                f"account {operation.account} in {org} has no login GitHub gives: {error}"
            ) from error

    def _read[T](self, org: str, operation: TeamMemberOperation, read: Callable[[], T]) -> T:
        try:
            return read()
        except ApiError as error:
            raise WriteRefused(
                f"account {operation.account} in {org}'s team {operation.team}: {error}"
            ) from error

    def _write(self, org: str, operation: TeamMemberOperation, write: Callable[[], None]) -> None:
        try:
            write()
        except ApiError as error:
            raise WriteRefused(
                f"account {operation.account} in {org}'s team {operation.team}: {error}"
            ) from error
