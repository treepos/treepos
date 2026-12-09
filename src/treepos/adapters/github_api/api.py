"""The small client protocol the GitHub adapter is written against: only the calls it makes.

githubkit fills it, and is pre-1.0, so the protocol contains it: another client, such as plain
httpx, fills the same protocol without the readers and writers changing. Each call gives GitHub's
data as plain values, and a failure as an `ApiError`.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Literal, Protocol

from treepos.github.mark_properties.definitions import Definition

UNAUTHENTICATED = 401  # the status for a credential GitHub doesn't take, which another key may mend
NOT_FOUND = 404  # the status for what isn't there, or what the credential can't see


class ApiError(Exception):
    """A call GitHub answered with an error, or that never reached it."""

    def __init__(self, message: str, *, status: int | None = None, retried: bool = False) -> None:
        super().__init__(message)
        self.status = status  # GitHub's HTTP status; none when the call never got an answer
        # tried again on a 5xx or a lost answer, so GitHub may already have carried it out
        self.retried = retried


@dataclass(frozen=True)
class Account:
    """An account as GitHub's REST API names it."""

    id: int
    login: str


@dataclass(frozen=True)
class TeamData:
    """A team as GitHub's REST API gives it."""

    id: int
    name: str
    slug: str
    privacy: str
    parent: str | None  # the parent's name
    description: str | None = None  # GitHub's null where it's empty
    notification_setting: str | None = None


class TeamsApi(Protocol):
    def teams(self, org: str) -> list[TeamData]:
        """Every team in `org`, every page of them."""
        ...

    def create_team(
        self,
        org: str,
        *,
        name: str,
        privacy: str,
        parent_id: int | None,
        provider: Mapping[str, object] | None = None,
    ) -> None:
        """Make a team, with any provider settings, its `description` and `notification_setting`."""
        ...

    def update_team(self, org: str, slug: str, changes: Mapping[str, object]) -> None:
        """Change a team's `name`, `privacy`, `parent_team_id`, which none clears, or provider
        settings."""
        ...

    def delete_team(self, org: str, slug: str) -> None: ...


@dataclass(frozen=True)
class InvitationData:
    """An org invitation as GitHub's REST API gives it."""

    login: str | None  # the invitee's; none for an invitation by email
    role: str  # GitHub's name for it: `direct_member`, `admin`, `billing_manager` and others


class OrgMembersApi(Protocol):
    def members(self, org: str, *, role: Literal["admin", "member"]) -> list[int]:
        """The account IDs of `org`'s members in `role`, every page of them."""
        ...

    def invitations(self, org: str) -> list[InvitationData]:
        """Every invitation to `org` not yet accepted, every page of them."""
        ...

    def account_id(self, login: str) -> int: ...

    def login(self, account_id: int) -> str: ...

    def invite(
        self, org: str, account_id: int, *, role: Literal["admin", "direct_member"]
    ) -> None: ...

    def membership_state(self, org: str, login: str) -> str | None:
        """`active` or `pending`, GitHub's state for `login` in `org`; none if they're neither."""
        ...

    def set_membership(self, org: str, login: str, *, role: Literal["admin", "member"]) -> None:
        """Set a member's role; GitHub invites someone not in the org instead."""
        ...

    def remove_membership(self, org: str, login: str) -> None:
        """Remove a member, or cancel their invitation, as GitHub documents."""
        ...


@dataclass(frozen=True)
class TeamMemberData:
    """A team's member as GitHub's REST API lists them."""

    account: int
    role: str | None  # GitHub's name for it, where it says
    inherited: bool | None  # whether they're in it only through a child team, where GitHub says


class TeamMembersApi(Protocol):
    def teams(self, org: str) -> list[TeamData]: ...

    def team_members(self, org: str, slug: str) -> list[TeamMemberData]:
        """Everyone GitHub lists in the team, its child teams' members too, every page."""
        ...

    def team_invitations(self, org: str, slug: str) -> list[InvitationData]:
        """Every invitation to the org that adds its invitee to the team, every page."""
        ...

    def members(self, org: str, *, role: Literal["admin", "member"]) -> list[int]: ...

    def account_id(self, login: str) -> int: ...

    def login(self, account_id: int) -> str: ...

    def team_membership_state(self, org: str, slug: str, login: str) -> str | None:
        """`active` or `pending`, GitHub's state for `login` in the team; none if neither."""
        ...

    def set_team_membership(self, org: str, slug: str, login: str) -> None:
        """Add someone to the team as a plain member, or make them one; GitHub invites someone
        not in the org."""
        ...

    def remove_team_membership(self, org: str, slug: str, login: str) -> None: ...


@dataclass(frozen=True)
class RepoData:
    """A repo as GitHub's REST API lists it, with the provider settings its listing holds."""

    id: int
    name: str
    visibility: str
    topics: tuple[str, ...]
    archived: bool
    settings: Mapping[str, object] = field(default_factory=dict[str, object])


@dataclass(frozen=True)
class RepoAlone:
    """A repo as GitHub's REST API gives it read by its name: its ID and custom property values."""

    id: int
    properties: Mapping[str, str | tuple[str, ...]]  # a multi-select's as a tuple, none left out


class ReposApi(Protocol):
    def repos(self, org: str) -> list[RepoData]:
        """Every repo in `org`, every page of them."""
        ...

    def property_values(self, org: str) -> dict[int, dict[str, str | tuple[str, ...]]]:
        """Each repo's custom property values, by its ID, every page of them: a multi-select's as
        a tuple, and a property with no value left out."""
        ...

    def repo_settings(self, org: str, name: str) -> dict[str, object]:
        """A repo's provider settings that only reading it alone holds, as GitHub names them."""
        ...

    def repo_alone(self, org: str, name: str) -> RepoAlone:
        """A repo read by its name, not from the org's listing, which can show a new one only
        some moments on."""
        ...

    def create_repo(
        self, org: str, *, name: str, visibility: str, properties: Mapping[str, str]
    ) -> int:
        """Make a repo: the ID GitHub gives it."""
        ...

    def update_repo(self, org: str, name: str, changes: Mapping[str, object]) -> None:
        """Change a repo's `name`, `visibility`, `archived` or provider settings."""
        ...

    def set_topics(self, org: str, name: str, topics: tuple[str, ...]) -> None: ...

    def set_properties(self, org: str, name: str, values: Mapping[str, str]) -> None: ...


@dataclass(frozen=True)
class OrgData:
    plan: str | None  # as GitHub names it; none where the signed-in account can't see it
    settings: dict[str, object]  # by GitHub's name, as GitHub answered


class OrgApi(Protocol):
    def org(self, org: str) -> OrgData: ...

    def update_org(self, org: str, changes: Mapping[str, object]) -> None: ...


class MarkPropertiesApi(Protocol):
    def property_definitions(self, org: str) -> list[Definition]: ...

    def define_properties(self, org: str, definitions: tuple[Definition, ...]) -> None: ...


@dataclass(frozen=True)
class FileData:
    """What's at a path in a repo, as GitHub's contents API gives it."""

    kind: str  # GitHub's `type`: `file`, `dir`, `symlink` or `submodule`
    content: bytes | None  # a file's bytes; none for anything else, or a file too big to be sent


class SourceApi(Protocol):
    def file(self, owner: str, repo: str, path: str, *, ref: str) -> FileData:
        """What's at `path` in `owner/repo` at `ref`, a branch or a commit's SHA."""
        ...

    def default_branch(self, owner: str, repo: str) -> str:
        """The name of `owner/repo`'s default branch."""
        ...

    def branches(self, owner: str, repo: str) -> list[str]:
        """Every branch of `owner/repo`, by name, every page of them."""
        ...

    def compare(self, owner: str, repo: str, base: str, head: str) -> str:
        """How `head` stands to `base` in `owner/repo`, as GitHub's compare API says: `ahead`,
        `behind`, `identical` or `diverged`."""
        ...
