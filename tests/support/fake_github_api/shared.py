"""What each kind's fake shares: the in-memory GitHub, the record of the calls sent and the failures
a test sets, accounts' logins, and the endpoints two kinds' clients both read (the org's teams and
members, and accounts), as the adapter's shared client holds them.

What it owns of how GitHub's REST API shows the in-memory GitHub's state:

- A team's slug, as GitHub gave it (`reslug`), and its parent as its name.
- A role as GitHub names it: an owner `admin` and a member `member` in the org's listing, and an
  invitee `admin` or `direct_member`; a membership's state `active` or `pending`.
- GitHub's answers to what it refuses: a write the in-memory GitHub refuses is a 422, and anything
  in an org or repo that isn't there a 404.
- An account's login, which GitHub's API names by login and the in-memory GitHub by ID: a login is
  `user-<id>` unless given in `accounts`.
"""

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, replace
from typing import Any, Literal

from tests.support.api_errors import not_found, unprocessable
from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.api.people import InvitationData
from treepos.adapters.github_api.api.teams import TeamData
from treepos.adapters.memory_github.org_members import OrgMembersReader
from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.adapters.memory_github.teams import TeamsReader
from treepos.github.org_member.model import OrgMember
from treepos.github.org_member.model import Role as OrgRole
from treepos.github.repository.marks import UnreadableMarks
from treepos.ports.github import WriteRefused

ROLES: Mapping[str, OrgRole] = {"admin": "owner", "member": "member", "direct_member": "member"}
INVITED_AS: Mapping[OrgRole, str] = {"owner": "admin", "member": "direct_member"}


@dataclass
class _Failure:
    error: ApiError
    on: frozenset[str] | None  # the calls it fails, or none for every one
    times: int | None  # how many it fails before they succeed, or none for always


class SharedFake:
    def __init__(
        self,
        *orgs: str,
        creator: int | None = None,
        accounts: Mapping[int, str] | None = None,
    ) -> None:
        self.github = MemoryGitHub(orgs=orgs, creator=creator)
        self.calls = list[tuple[object, ...]]()
        self._writes = list[tuple[object, ...]]()
        self._failures = list[_Failure]()
        self._logins = dict(accounts or {})
        self._gone = set[int]()
        self._slugs = dict[tuple[str, int], str]()
        self._team_as = dict[tuple[str, str], dict[str, Any]]()
        self._teams_also = dict[str, list[TeamData]]()
        self._invitations_also = dict[tuple[str, str | None], list[InvitationData]]()

    # -- what a test says GitHub holds that the in-memory GitHub can't --------------------------

    def reslug(self, org: str, team: str, slug: str) -> None:
        """GitHub gave the team treepos knows as `team` the slug `slug`, not its name's, until the
        team is renamed."""
        found = self.github.teams(org)[team]
        assert found.id is not None
        self._slugs[(org, found.id)] = slug

    def lists_team_as(self, org: str, team: str, **fields: Any) -> None:
        """GitHub lists the team treepos knows as `team` with these `TeamData` fields instead."""
        self._team_as.setdefault((org, team), {}).update(fields)

    def lists_team_also(self, org: str, team: TeamData) -> None:
        """GitHub lists this team too, one the in-memory GitHub holds no place for."""
        self._teams_also.setdefault(org, []).append(team)

    def lists_invitation_also(
        self, org: str, invitation: InvitationData, *, team: str | None = None
    ) -> None:
        """GitHub lists this invitation too, such as one by email or to another role, one the
        in-memory GitHub holds none of; to the team treepos knows as `team`, if one is given."""
        self._invitations_also.setdefault((org, team), []).append(invitation)

    def account_is_gone(self, account: int) -> None:
        """GitHub has no login for this account."""
        self._gone.add(account)

    def fail(
        self, error: ApiError, *, on: Iterable[str] | None = None, times: int | None = None
    ) -> None:
        """The calls named `on`, or every call, raise `error`: the first `times` of them, or
        always."""
        self._failures.append(_Failure(error, None if on is None else frozenset(on), times))

    # -- what a test reads back to see what was sent --------------------------------------------

    @property
    def writes(self) -> list[tuple[object, ...]]:
        """The calls that change GitHub, in order, each its name and arguments."""
        return list(self._writes)

    def calls_to(self, name: str) -> list[tuple[object, ...]]:
        return [call for call in self.calls if call[0] == name]

    # -- the endpoints two kinds read --------------------------------------------------------

    def account_id(self, login: str) -> int:
        self.call("account_id", login)
        for account, name in self._logins.items():
            if name == login:
                return account
        if login.startswith("user-") and login[5:].isdigit():
            return int(login[5:])
        raise not_found()

    def login(self, account_id: int) -> str:
        self.call("login", account_id)
        if account_id in self._gone:
            raise not_found()
        return self._logins.get(account_id, f"user-{account_id}")

    def teams(self, org: str) -> list[TeamData]:
        self.call("teams", org)
        self.known(org)
        teams = TeamsReader(self.github).read(org)
        listed = [
            replace(
                TeamData(
                    team.id or 0,
                    team.name,
                    self.slug(org, key),
                    team.privacy,
                    None if team.parent is None else teams[team.parent].name,
                    team.description or None,
                    team.notification_setting,
                ),
                **self._team_as.get((org, key), {}),
            )
            for key, team in teams.items()
        ]
        return listed + self._teams_also.get(org, [])

    def members(self, org: str, *, role: Literal["admin", "member"]) -> list[int]:
        self.call("members", org, role)
        self.known(org)
        return [
            m.account
            for m in self.org_members(org).values()
            if not m.pending and m.role == ROLES[role]
        ]

    # -- for the kinds' fakes --------------------------------------------------------------------

    def call(self, name: str, *args: object) -> None:
        """Log the call, and fail it if a test said it fails."""
        self.calls.append((name, *args))
        for failure in self._failures:
            if failure.on is not None and name not in failure.on:
                continue
            if failure.times is None:
                raise failure.error
            if failure.times > 0:
                failure.times -= 1
                raise failure.error

    def call_writing(self, name: str, *args: object) -> None:
        """Log the call among the writes too, and fail it if a test said it fails."""
        self._writes.append((name, *args))
        self.call(name, *args)

    def known(self, org: str) -> None:
        if org not in self.github.orgs:
            raise not_found()

    def write(self, write: Callable[[], None]) -> None:
        try:
            write()
        except (WriteRefused, UnreadableMarks) as refused:
            raise unprocessable(str(refused)) from refused

    def org_members(self, org: str) -> dict[int, OrgMember]:
        """The org's members and invitees by account ID, as the in-memory GitHub reads them."""
        return {m.account: m for m in OrgMembersReader(self.github).read(org).values()}

    def named(self, account: int) -> str:
        return self._logins.get(account, f"user-{account}")

    def invitations_also(self, org: str, team: str | None = None) -> list[InvitationData]:
        """The invitations a test says GitHub lists too, to the org or to the team held under
        `team`."""
        return self._invitations_also.get((org, team), [])

    def slug(self, org: str, key: str) -> str:
        """The slug GitHub gave the team held under `key`."""
        team_id = self.github.teams(org)[key].id
        return self._slugs.get((org, team_id or 0), key)

    def team(self, org: str, slug: str) -> str:
        """The key the in-memory GitHub holds the team GitHub gave `slug` under."""
        self.known(org)
        for key in self.github.teams(org):
            if self.slug(org, key) == slug:
                return key
        raise not_found()

    def renamed(self, org: str, name: str) -> None:
        """The team now named `name` has its name's slug again."""
        self._slugs.pop((org, self.id_of(org, name)), None)

    def id_of(self, org: str, name: str) -> int:
        return next(t.id or 0 for t in self.github.teams(org).values() if t.name == name)

    def parent(self, org: str, team_id: int) -> str:
        for key, team in self.github.teams(org).items():
            if team.id == team_id:
                return key
        raise unprocessable("there's no such parent team")
