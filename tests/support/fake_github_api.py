"""GitHub's REST API as the GitHub adapter's client protocols see it, kept in memory.

One `FakeGitHubApi` fills every client protocol of `treepos.adapters.github_api.api` (teams, org
members, team members, repos, mark properties and the org), so the adapter's real readers and
writers run against it with no HTTP. It keeps its state in the in-memory GitHub (`.github`), and
what GitHub's rules say is that GitHub's: every write but defining custom properties goes through
its writers (an archive through `ArchiveRepo`, so a marked repo's archive is refused where the org
doesn't define the marks, a state GitHub can't be in), and where its readers say who is in the
org, who is in a team and which teams there are, the fake reads them there, so a rule changed in
the in-memory GitHub is felt by every contract run over this fake.

What the fake owns is how GitHub's REST API shows what the in-memory GitHub holds, which the
in-memory GitHub, a model of GitHub's state and rules, has no place for:

- A team's slug, as GitHub gave it (`reslug`), and its parent as its name.
- A team's member list: the org's owners are listed as maintainers, however the team holds them;
  someone in the team only through a child team is listed once, as inherited; and someone only
  invited is no member, but an invitation to the team. An invitation shows as `admin` or
  `direct_member`, as GitHub names the role.
- The org's repo listing: only the settings GitHub's listing holds (`LISTED`, the rest are read
  from the repo alone), an empty description or homepage as null, and a custom property's value
  only for a property the org defines, since GitHub holds no value of one it doesn't. A repo read
  by its name gives every setting, and its custom property values beside them.
- A custom property's definition as the org holds it, which the in-memory GitHub, defining the
  names only, doesn't keep: defining sets each definition sent, and only those, as GitHub's call
  creates or updates each, so an adapter sending the wrong ones is read back as defined otherwise.
  A property the in-memory GitHub was given by name reads as treepos defines it.
- The org's own settings as GitHub answers them: a profile setting, which anyone may see, left out
  when it's empty, but its description, which is null, as a sandbox run found.
- The org's update changing who may create private repos before public, and refusing to let
  members create only private ones, which it does below GitHub Enterprise Cloud, the only plans the
  fake's orgs are on.
- A role as GitHub names it: an owner `admin` and a member `member` in the org's listing, and an
  invitee `admin` or `direct_member`; a membership's state `active` or `pending`.
- GitHub's answers to what it refuses: a write the in-memory GitHub refuses is a 422, and anything
  in an org or repo that isn't there a 404.
- An account's login, which GitHub's API names by login and the in-memory GitHub by ID: a login is
  `user-<id>` unless given in `accounts`.

What the in-memory GitHub can't hold, because GitHub holds it in ways treepos doesn't (a slug
GitHub gave a team that isn't its name's, a repo visibility treepos doesn't know, a listing that
can't be read), a test says to the fake itself: `reslug`, `lists_team_as`, `lists_repo_as`,
`lists_team_also`, `lists_invitation_also`, `values_of`, `defined_as`, `omits_from_team_lists`,
`account_is_gone`. A call that must fail is `fail`. Every call is logged in `calls`, and the
writes among them in `writes`, for a test about what's never sent, the order, or what a read
costs.
"""

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, replace
from typing import Any, Literal, cast

from tests.support.api_errors import not_found, unprocessable
from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.api.organization import OrgData
from treepos.adapters.github_api.api.people import InvitationData
from treepos.adapters.github_api.api.repos import RepoData
from treepos.adapters.github_api.api.team_members import TeamMemberData
from treepos.adapters.github_api.api.teams import TeamData
from treepos.adapters.memory_github.org_members import OrgMembersReader, OrgMembersWriter
from treepos.adapters.memory_github.organization import OrgWriter
from treepos.adapters.memory_github.repos import ReposWriter
from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.adapters.memory_github.team_members import TeamMembersReader, TeamMembersWriter
from treepos.adapters.memory_github.teams import TeamsReader, TeamsWriter
from treepos.github.mark_properties.definitions import DEFINITIONS, Definition
from treepos.github.org_member.model import OrgMember
from treepos.github.org_member.model import Role as OrgRole
from treepos.github.org_member.operations import Invite, Remove, SetRole
from treepos.github.organization.operations import UpdateOrg
from treepos.github.organization.settings import CREATES, CREATES_PRIVATE, CREATES_PUBLIC
from treepos.github.repository.marks import Marks, UnreadableMarks, marks_of
from treepos.github.repository.model import Repo, Visibility
from treepos.github.repository.operations import (
    ArchiveRepo,
    CreateRepo,
    RestoreRepo,
    SetMarks,
    UpdateRepo,
)
from treepos.github.repository.provider import LISTED, TEXT
from treepos.github.team.model import Privacy, Team
from treepos.github.team.operations import CreateTeam, DeleteTeam, UpdateTeam
from treepos.github.team_member.operations import Add
from treepos.github.team_member.operations import Remove as RemoveFromTeam
from treepos.ports.github import WriteRefused

WRITES = frozenset(
    {
        "create_team",
        "update_team",
        "delete_team",
        "invite",
        "set_membership",
        "remove_membership",
        "set_team_membership",
        "remove_team_membership",
        "create_repo",
        "update_repo",
        "set_topics",
        "set_properties",
        "define_properties",
        "update_org",
    }
)
"""The calls that change GitHub, by their name on the client protocols."""

PRIVATE_ONLY = "Private-only repository creation policy is not allowed for this organization."

_ROLES: Mapping[str, OrgRole] = {"admin": "owner", "member": "member", "direct_member": "member"}
_INVITED_AS: Mapping[OrgRole, str] = {"owner": "admin", "member": "direct_member"}


@dataclass
class _Failure:
    error: ApiError
    on: frozenset[str] | None  # the calls it fails, or none for every one
    times: int | None  # how many it fails before they succeed, or none for always


class FakeGitHubApi:
    def __init__(
        self,
        *orgs: str,
        creator: int | None = None,
        accounts: Mapping[int, str] | None = None,
    ) -> None:
        self.github = MemoryGitHub(orgs=orgs, creator=creator)
        self.calls = list[tuple[object, ...]]()
        self._logins = dict(accounts or {})
        self._gone = set[int]()
        self._failures = list[_Failure]()
        self._slugs = dict[tuple[str, int], str]()
        self._team_as = dict[tuple[str, str], dict[str, Any]]()
        self._repo_as = dict[tuple[str, str], dict[str, Any]]()
        self._teams_also = dict[str, list[TeamData]]()
        self._invitations_also = dict[tuple[str, str | None], list[InvitationData]]()
        self._values = dict[tuple[str, int], dict[str, str | tuple[str, ...]]]()
        self._definitions = dict[tuple[str, str], Definition]()
        self._unsaid = frozenset[str]()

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

    def lists_repo_as(self, org: str, name: str, **fields: Any) -> None:
        """GitHub gives the repo `name` with these `RepoData` fields instead, listed or read by
        its name."""
        self._repo_as.setdefault((org, name.lower()), {}).update(fields)

    def lists_invitation_also(
        self, org: str, invitation: InvitationData, *, team: str | None = None
    ) -> None:
        """GitHub lists this invitation too, such as one by email or to another role, one the
        in-memory GitHub holds none of; to the team treepos knows as `team`, if one is given."""
        self._invitations_also.setdefault((org, team), []).append(invitation)

    def values_of(self, org: str, repo: str, values: Mapping[str, str | tuple[str, ...]]) -> None:
        """GitHub holds exactly these custom property values for the repo, its marks or not."""
        found = next(r for r in self.github.repos(org).values() if r.name == repo)
        assert found.id is not None
        self._values[(org, found.id)] = dict(values)

    def defined_as(self, org: str, definition: Definition) -> None:
        """The org defines the custom property with this definition, as someone may have changed
        it by hand."""
        self.github.properties(org).add(definition.name)
        self._definitions[(org, definition.name)] = definition

    def account_is_gone(self, account: int) -> None:
        """GitHub has no login for this account."""
        self._gone.add(account)

    def omits_from_team_lists(self, *fields: Literal["role", "inherited"]) -> None:
        """A team's member list leaves out each member's `role`, or whether they're `inherited`,
        the word of who's in the team only through a child."""
        self._unsaid = frozenset(fields)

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
        return [call for call in self.calls if call[0] in WRITES]

    def calls_to(self, name: str) -> list[tuple[object, ...]]:
        return [call for call in self.calls if call[0] == name]

    # -- accounts ------------------------------------------------------------------------------

    def account_id(self, login: str) -> int:
        self._call("account_id", login)
        for account, name in self._logins.items():
            if name == login:
                return account
        if login.startswith("user-") and login[5:].isdigit():
            return int(login[5:])
        raise not_found()

    def login(self, account_id: int) -> str:
        self._call("login", account_id)
        if account_id in self._gone:
            raise not_found()
        return self._logins.get(account_id, f"user-{account_id}")

    # -- teams ---------------------------------------------------------------------------------

    def teams(self, org: str) -> list[TeamData]:
        self._call("teams", org)
        self._known(org)
        teams = TeamsReader(self.github).read(org)
        listed = [
            replace(
                TeamData(
                    team.id or 0,
                    team.name,
                    self._slug(org, key),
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

    def create_team(
        self,
        org: str,
        *,
        name: str,
        privacy: str,
        parent_id: int | None,
        provider: Mapping[str, object] | None = None,
    ) -> None:
        self._call("create_team", org, name, privacy, parent_id, dict(provider or {}))
        self._known(org)
        parent = None if parent_id is None else self._parent(org, parent_id)
        settings = dict(provider or {})
        team = Team(
            name,
            cast("Privacy", privacy),
            parent,
            description=cast("str | None", settings.get("description")),
            notification_setting=cast("Any", settings.get("notification_setting")),
        )
        self._write(lambda: TeamsWriter(self.github).run(org, CreateTeam(team)))

    def update_team(self, org: str, slug: str, changes: Mapping[str, object]) -> None:
        self._call("update_team", org, slug, dict(changes))
        key = self._team(org, slug)
        model = {k: v for k, v in changes.items() if k != "parent_team_id"}
        if "parent_team_id" in changes:
            parent = changes["parent_team_id"]
            model["parent"] = (
                None if parent is None else self._parent(org, int(cast("int", parent)))
            )
        self._write(
            lambda: TeamsWriter(self.github).run(org, UpdateTeam(key, changes=model, expect={}))
        )
        if "name" in changes:  # a renamed team's slug is its name's again
            self._slugs.pop((org, self._id_of(org, str(changes["name"]))), None)

    def delete_team(self, org: str, slug: str) -> None:
        self._call("delete_team", org, slug)
        key = self._team(org, slug)
        self._write(lambda: TeamsWriter(self.github).run(org, DeleteTeam(key, expect={})))

    # -- org members ---------------------------------------------------------------------------

    def members(self, org: str, *, role: Literal["admin", "member"]) -> list[int]:
        self._call("members", org, role)
        self._known(org)
        return [
            m.account
            for m in self._org_members(org).values()
            if not m.pending and m.role == _ROLES[role]
        ]

    def invitations(self, org: str) -> list[InvitationData]:
        self._call("invitations", org)
        self._known(org)
        pending = [
            InvitationData(self._named(m.account), _INVITED_AS[m.role])
            for m in self._org_members(org).values()
            if m.pending
        ]
        return pending + self._invitations_also.get((org, None), [])

    def invite(self, org: str, account_id: int, *, role: Literal["admin", "direct_member"]) -> None:
        self._call("invite", org, account_id, role)
        self._known(org)
        self._write(
            lambda: OrgMembersWriter(self.github).run(org, Invite(account_id, _ROLES[role]))
        )

    def membership_state(self, org: str, login: str) -> str | None:
        self._call("membership_state", org, login)
        self._known(org)
        member = self._org_members(org).get(self.account_id(login))
        return None if member is None else "pending" if member.pending else "active"

    def set_membership(self, org: str, login: str, *, role: Literal["admin", "member"]) -> None:
        self._call("set_membership", org, login, role)
        self._known(org)
        account = self.account_id(login)
        operation = (
            SetRole(account, _ROLES[role], expect={})
            if account in self._org_members(org)
            else Invite(account, _ROLES[role])  # GitHub invites someone not in the org
        )
        self._write(lambda: OrgMembersWriter(self.github).run(org, operation))

    def remove_membership(self, org: str, login: str) -> None:
        self._call("remove_membership", org, login)
        self._known(org)
        account = self.account_id(login)
        self._write(lambda: OrgMembersWriter(self.github).run(org, Remove(account, expect={})))

    # -- team members --------------------------------------------------------------------------

    def team_members(self, org: str, slug: str) -> list[TeamMemberData]:
        self._call("team_members", org, slug)
        key = self._team(org, slug)
        people, in_teams = self._org_members(org), TeamMembersReader(self.github).read(org).values()
        below = _descendants(TeamsReader(self.github).read(org), key)
        direct = {m.account: m.role for m in in_teams if m.team == key}
        through_a_child = {
            m.account for m in in_teams if m.team in below and m.account not in direct
        }
        listed = [
            TeamMemberData(
                account,
                "maintainer" if role == "maintainer" or people[account].role == "owner" else role,
                inherited=False,
            )
            for account, role in direct.items()
            if not people[account].pending  # only invited: an invitation, not a member
        ] + [
            TeamMemberData(account, "member", inherited=True)
            for account in sorted(through_a_child)
            if not people[account].pending
        ]
        return [
            replace(
                each,
                role=None if "role" in self._unsaid else each.role,
                inherited=None if "inherited" in self._unsaid else each.inherited,
            )
            for each in listed
        ]

    def team_invitations(self, org: str, slug: str) -> list[InvitationData]:
        self._call("team_invitations", org, slug)
        key = self._team(org, slug)
        people = self._org_members(org)
        pending = [
            InvitationData(self._named(m.account), _INVITED_AS[people[m.account].role])
            for m in TeamMembersReader(self.github).read(org).values()
            if m.team == key and people[m.account].pending
        ]
        return pending + self._invitations_also.get((org, key), [])

    def team_membership_state(self, org: str, slug: str, login: str) -> str | None:
        self._call("team_membership_state", org, slug, login)
        key = self._team(org, slug)
        account = self.account_id(login)
        in_team = any(
            m.team == key and m.account == account
            for m in TeamMembersReader(self.github).read(org).values()
        )
        if not in_team:
            return None
        return "pending" if self._org_members(org)[account].pending else "active"

    def set_team_membership(self, org: str, slug: str, login: str) -> None:
        self._call("set_team_membership", org, slug, login)
        key, account = self._team(org, slug), self.account_id(login)
        self._write(lambda: TeamMembersWriter(self.github).run(org, Add(key, account)))

    def remove_team_membership(self, org: str, slug: str, login: str) -> None:
        self._call("remove_team_membership", org, slug, login)
        key, account = self._team(org, slug), self.account_id(login)
        self._write(
            lambda: TeamMembersWriter(self.github).run(org, RemoveFromTeam(key, account, expect={}))
        )

    # -- repos ---------------------------------------------------------------------------------

    def repos(self, org: str) -> list[RepoData]:
        self._call("repos", org)
        self._known(org)
        return [self._listed(org, repo) for repo in self.github.repos(org).values()]

    def property_values(self, org: str) -> dict[int, dict[str, str | tuple[str, ...]]]:
        self._call("property_values", org)
        self._known(org)
        repos = self.github.repos(org).values()
        held = {repo.id: self._held(org, repo) for repo in repos if repo.id is not None}
        return {repo_id: values for repo_id, values in held.items() if values is not None}

    def repo(self, org: str, name: str) -> RepoData:
        self._call("repo", org, name)
        repo = self._repo(org, name)
        listed = self._listed(org, repo)
        rest = repo.provider.model_dump(exclude_none=True)
        settings = {**listed.settings, **{k: v for k, v in rest.items() if k not in LISTED}}
        read = replace(listed, settings=settings, properties=self._held(org, repo) or {})
        return replace(read, **self._repo_as.get((org, repo.name.lower()), {}))

    def _held(self, org: str, repo: Repo) -> dict[str, str | tuple[str, ...]] | None:
        """`repo`'s custom property values, none where it holds none."""
        assert repo.id is not None
        if (org, repo.id) in self._values:
            return self._values[(org, repo.id)]
        if repo.marks is None:
            return None
        defined = self.github.properties(org)  # GitHub holds no value of a property not defined
        return {k: v for k, v in repo.marks.values().items() if k in defined}

    def create_repo(
        self, org: str, *, name: str, visibility: str, properties: Mapping[str, str]
    ) -> int:
        self._call("create_repo", org, name, visibility, dict(properties))
        self._known(org)
        repo = Repo(name, cast("Visibility", visibility), marks=self._marks(properties))
        self._write(lambda: ReposWriter(self.github).run(org, CreateRepo(repo)))
        return self._repo(org, name).id or 0

    def update_repo(self, org: str, name: str, changes: Mapping[str, object]) -> None:
        self._call("update_repo", org, name, dict(changes))
        self._repo(org, name)
        rest = {k: v for k, v in changes.items() if k != "archived"}
        if rest:
            update = UpdateRepo(name, changes=rest, expect={})
            self._write(lambda: ReposWriter(self.github).run(org, update))
        if "archived" in changes:
            now = self._repo(org, str(rest.get("name", name)))
            if changes["archived"]:
                # GitHub's call changes no property, so the in-memory GitHub archives the repo
                # with the marks it has, or none where it has none
                archive = ArchiveRepo(now.name, cast("Marks", now.marks), expect={})
                self._write(lambda: ReposWriter(self.github).run(org, archive))
            else:
                restore = RestoreRepo(now.name, expect={})
                self._write(lambda: ReposWriter(self.github).run(org, restore))

    def set_topics(self, org: str, name: str, topics: tuple[str, ...]) -> None:
        self._call("set_topics", org, name, topics)
        self._repo(org, name)
        update = UpdateRepo(name, changes={"topics": topics}, expect={})
        self._write(lambda: ReposWriter(self.github).run(org, update))

    def set_properties(self, org: str, name: str, values: Mapping[str, str]) -> None:
        self._call("set_properties", org, name, dict(values))
        repo = self._repo(org, name)
        marks = self._marks(values)
        if marks is not None:
            self._values.pop((org, repo.id or 0), None)
            set_marks = SetMarks(name, marks, expect={})
            self._write(lambda: ReposWriter(self.github).run(org, set_marks))

    # -- mark properties -----------------------------------------------------------------------

    def property_definitions(self, org: str) -> list[Definition]:
        self._call("property_definitions", org)
        self._known(org)
        ours = {d.name: d for d in DEFINITIONS}
        return [
            self._definitions.get((org, name)) or ours.get(name) or Definition(name, "string")
            for name in sorted(self.github.properties(org))
        ]

    def define_properties(self, org: str, definitions: tuple[Definition, ...]) -> None:
        self._call("define_properties", org, definitions)
        self._known(org)
        for definition in definitions:  # as GitHub's call creates or updates each, and no other
            self.github.properties(org).add(definition.name)
            self._definitions[(org, definition.name)] = definition

    # -- the org -------------------------------------------------------------------------------

    def org(self, org: str) -> OrgData:
        self._call("org", org)
        self._known(org)
        return OrgData(self.github.plan(org), _answered(self.github.settings(org)))

    def update_org(self, org: str, changes: Mapping[str, object]) -> None:
        self._call("update_org", org, dict(changes))
        self._known(org)
        creating = self._creating(org, changes)
        self._write(lambda: OrgWriter(self.github).run(org, UpdateOrg({**creating, **changes}, {})))

    def _creating(self, org: str, changes: Mapping[str, object]) -> dict[str, object]:
        """Whether members may create repos at all, where `changes` say which they may: private
        first, then public, refusing to leave private alone in between."""
        may = dict(self.github.settings(org))
        for each in (CREATES_PRIVATE, CREATES_PUBLIC):
            if each not in changes:
                continue
            may[each] = changes[each]
            if may[CREATES_PRIVATE] and not may[CREATES_PUBLIC]:
                raise unprocessable(PRIVATE_ONLY)
        if not {CREATES_PRIVATE, CREATES_PUBLIC} & set(changes):
            return {}
        return {CREATES: bool(may[CREATES_PRIVATE] or may[CREATES_PUBLIC])}

    # -- the fake's own ------------------------------------------------------------------------

    def _call(self, name: str, *args: object) -> None:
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

    def _known(self, org: str) -> None:
        if org not in self.github.orgs:
            raise not_found()

    def _write(self, write: Callable[[], None]) -> None:
        try:
            write()
        except (WriteRefused, UnreadableMarks) as refused:
            raise unprocessable(str(refused)) from refused

    def _org_members(self, org: str) -> dict[int, OrgMember]:
        """The org's members and invitees by account ID, as the in-memory GitHub reads them."""
        return {m.account: m for m in OrgMembersReader(self.github).read(org).values()}

    def _named(self, account: int) -> str:
        return self._logins.get(account, f"user-{account}")

    def _slug(self, org: str, key: str) -> str:
        """The slug GitHub gave the team held under `key`."""
        team_id = self.github.teams(org)[key].id
        return self._slugs.get((org, team_id or 0), key)

    def _team(self, org: str, slug: str) -> str:
        """The key the in-memory GitHub holds the team GitHub gave `slug` under."""
        self._known(org)
        for key in self.github.teams(org):
            if self._slug(org, key) == slug:
                return key
        raise not_found()

    def _id_of(self, org: str, name: str) -> int:
        return next(t.id or 0 for t in self.github.teams(org).values() if t.name == name)

    def _parent(self, org: str, team_id: int) -> str:
        for key, team in self.github.teams(org).items():
            if team.id == team_id:
                return key
        raise unprocessable("there's no such parent team")

    def _repo(self, org: str, name: str) -> Repo:
        self._known(org)
        for repo in self.github.repos(org).values():
            if repo.name.lower() == name.lower():
                return repo
        raise not_found()

    def _marks(self, values: Mapping[str, str]) -> Marks | None:
        try:
            return marks_of(values) if values else None
        except UnreadableMarks as unreadable:
            raise unprocessable(str(unreadable)) from unreadable

    def _listed(self, org: str, repo: Repo) -> RepoData:
        provider = repo.provider.model_dump()
        settings = {name: provider[name] for name in LISTED if provider[name] is not None}
        settings |= {name: settings.get(name) or None for name in TEXT}
        data = RepoData(
            repo.id or 0, repo.name, repo.visibility, repo.topics, repo.archived, settings
        )
        return replace(data, **self._repo_as.get((org, repo.name.lower()), {}))


def _descendants(teams: Mapping[str, Team], key: str) -> set[str]:
    children = {k for k, team in teams.items() if team.parent == key}
    return children.union(*(_descendants(teams, child) for child in children))


# The org's settings GitHub leaves out of its answer when they're empty, as the sandbox's showed.
LEFT_OUT_EMPTY = ("name", "company", "email", "blog", "location", "twitter_username")


def _answered(settings: Mapping[str, object]) -> dict[str, object]:
    """An org's settings as GitHub answers them: an empty profile setting left out, but the
    description, which is null."""
    empty = {name for name in (*LEFT_OUT_EMPTY, "description") if not settings.get(name)}
    shown = {name: v for name, v in settings.items() if name not in empty}
    return shown | ({"description": None} if "description" in empty else {})
