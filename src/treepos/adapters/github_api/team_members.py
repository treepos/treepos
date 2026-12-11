"""Team members over GitHub's API: each team's direct members read into the model, and each
operation written.

GitHub lists a team's members with its child teams' too, each saying whether it's in the team only
through a child, and in what role; a team whose list doesn't say isn't read, a `ReadError`, since
treepos can't tell who's in it directly. An org owner is read as the plain member treepos makes
everyone, as `read_as` says. Someone invited to the org with the team is in it, pending, as a
plain member, unless they're listed already. Invitees are named by login, looked up for their
IDs. The reader reads what its token may see, as the teams and org members readers do: an owner
it can't see is read as a maintainer. Any call failing is a `ReadError`, never a team with no
members.

Each team is known by the slug treepos derives from its name, and named to GitHub by the slug
GitHub gave it, which a write reads first. GitHub names a member by login, so the login is looked
up from the ID first. Adding someone and making a maintainer a plain member are one call, which
sets them a plain member, and adds anyone not in the team: so a maintainer is made plain, or a
member removed, only where GitHub has them in the team, as the contract says. A write is made as
`writing.py` says, a refusal naming the membership.
"""

from collections.abc import Callable, Mapping
from functools import partial
from typing import assert_never

from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.api.team_members import TeamMembersApi
from treepos.adapters.github_api.team_names import TeamsClash, by_name
from treepos.adapters.github_api.writing import Done, gone, write
from treepos.github.team_member.address import address
from treepos.github.team_member.model import ROLES, TeamMember
from treepos.github.team_member.operations import Add, Demote, Remove, TeamMemberOperation
from treepos.github.team_member.read_as import INVITED_AS, read_as
from treepos.ports.github import ReadError, WriteRefused


class TeamMembersReader:
    def __init__(self, api: TeamMembersApi) -> None:
        self._api = api

    def read(self, org: str) -> Mapping[str, TeamMember]:
        try:
            owners = frozenset(self._api.members(org, role="admin"))
            members = [
                member
                for at, team in by_name(self._api.teams(org)).items()
                for member in self._team(org, at, team.slug, owners)
            ]
        except (ApiError, TeamsClash) as error:
            raise ReadError(f"{org}'s team members can't be read: {error}") from error
        return {address(member): member for member in members}

    def _team(self, org: str, at: str, named: str, owners: frozenset[int]) -> list[TeamMember]:
        """The members of the team treepos knows as `at`, which GitHub names `named`."""
        listed: dict[int, TeamMember] = {}
        for each in self._api.team_members(org, named):
            if each.inherited is None or each.role not in ROLES:
                raise ReadError(f"GitHub doesn't say who's in {org}'s team {at} directly")
            if not each.inherited:
                role = read_as(each.role, owner=each.account in owners)
                listed[each.account] = TeamMember(at, each.account, role)
        for invited in self._api.team_invitations(org, named):
            if invited.login is not None:
                account = self._api.account_id(invited.login)
                listed.setdefault(account, TeamMember(at, account, INVITED_AS))
        return list(listed.values())


class TeamMembersWriter:
    def __init__(self, api: TeamMembersApi) -> None:
        self._api = api

    def run(self, org: str, operation: TeamMemberOperation) -> None:
        login = self._login(org, operation)
        team = self._named(org, operation)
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
                remove = partial(self._api.remove_team_membership, org, team, login)
                self._write(org, operation, remove, done=gone)
            case _:
                assert_never(operation)

    def _named(self, org: str, operation: TeamMemberOperation) -> str:
        """The slug GitHub gave the team treepos knows as the operation's."""
        teams = self._read(org, operation, lambda: by_name(self._api.teams(org)))
        if (found := teams.get(operation.team)) is None:
            raise WriteRefused(f"there's no team {operation.team} in {org}")
        return found.slug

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
        except (ApiError, TeamsClash) as error:
            raise WriteRefused(
                f"account {operation.account} in {org}'s team {operation.team}: {error}"
            ) from error

    def _write(
        self,
        org: str,
        operation: TeamMemberOperation,
        call: Callable[[], None],
        *,
        done: Done | None = None,
    ) -> None:
        write(f"account {operation.account} in {org}'s team {operation.team}", call, done=done)
