"""Teams over GitHub's API: an org's teams read into the model, and each operation written.

The reader reads what its token may see: a token that isn't an owner's sees no secret team, so the
credential is what ensures a read is the org's whole; its checks come with the credential's kind.
A failed read is a `ReadError`, never an org with no teams. Each team is known by the slug treepos
derives from its name, a parent too, and named to GitHub by the slug GitHub gave it, so a write
reads the teams first, each write afresh, since an earlier one may have made or renamed a team;
GitHub names a parent by its ID, which the same read gives. A write is made as `writing.py` says,
a refusal naming the team; a rename is read back by the team's new name, and a create by its name,
privacy and parent, in the org's list of teams, which can show a new team only some moments on.
"""

from collections.abc import Callable, Mapping
from typing import assert_never, cast, get_args

from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.api.teams import TeamData, TeamsApi
from treepos.adapters.github_api.team_names import TeamsClash, by_name
from treepos.adapters.github_api.writing import Done, gone, write
from treepos.github.team.model import PRIVACIES, Team
from treepos.github.team.operations import CreateTeam, DeleteTeam, TeamOperation, UpdateTeam
from treepos.github.team.provider import PROVIDER, Notification
from treepos.github.team.settings import SETTINGS
from treepos.github.team.slug import slug
from treepos.ports.github import ReadError, WriteRefused

NOTIFICATIONS: tuple[str, ...] = get_args(Notification.__value__)


class TeamsReader:
    def __init__(self, api: TeamsApi) -> None:
        self._api = api

    def read(self, org: str) -> Mapping[str, Team]:
        try:
            listed = by_name(self._api.teams(org))
        except ApiError as error:
            raise ReadError(f"{org}'s teams can't be read: {error}") from error
        except TeamsClash as clash:
            raise ReadError(f"{org}'s teams can't be read: {clash}") from clash
        teams: dict[str, Team] = {}
        for at, each in listed.items():
            if each.privacy not in PRIVACIES:
                raise ReadError(f"{org}'s team {each.slug} has a privacy treepos doesn't know")
            parent = None if each.parent is None else slug(each.parent)
            if each.notification_setting not in (None, *NOTIFICATIONS):
                raise ReadError(
                    f"{org}'s team {each.slug} has a notification setting treepos doesn't know"
                )
            notification = cast(Notification | None, each.notification_setting)
            teams[at] = Team(
                each.name, each.privacy, parent, each.id, each.description or "", notification
            )
        return teams


class TeamsWriter:
    def __init__(self, api: TeamsApi) -> None:
        self._api = api

    def run(self, org: str, operation: TeamOperation) -> None:
        match operation:
            case CreateTeam(team=team):
                parent = None if team.parent is None else self._parent(org, team.parent)
                self._write(
                    org,
                    team.slug,
                    lambda: self._api.create_team(
                        org,
                        name=team.name,
                        privacy=team.privacy,
                        parent_id=parent,
                        provider={f: v for f in PROVIDER if (v := getattr(team, f)) is not None},
                    ),
                    done=lambda _: self._made(org, team),
                )
            case UpdateTeam(slug=at, changes=changes):
                body = self._body(org, at, changes)
                named = self._named(org, at)
                renamed = str(body["name"]) if "name" in body else None
                done: Done | None = None if renamed is None else (lambda _: self._has(org, renamed))
                self._write(org, at, lambda: self._api.update_team(org, named, body), done=done)
            case DeleteTeam(slug=at):
                named = self._named(org, at)
                self._write(org, at, lambda: self._api.delete_team(org, named), done=gone)
            case _:
                assert_never(operation)

    def _write(
        self,
        org: str,
        at: str,
        call: Callable[[], None],
        *,
        done: Done | None = None,
    ) -> None:
        write(f"team {at} in {org}", call, done=done)

    def _made(self, org: str, team: Team) -> bool:
        """Whether GitHub has a team as `team` was sent: its exact name, its privacy, its parent."""
        try:
            return any(
                (each.name, each.privacy, None if each.parent is None else slug(each.parent))
                == (team.name, team.privacy, team.parent)
                for each in self._api.teams(org)
            )
        except ApiError:
            return False

    def _has(self, org: str, name: str) -> bool:
        """Whether GitHub has a team named `name`, exactly."""
        try:
            return any(team.name == name for team in self._api.teams(org))
        except ApiError:
            return False

    def _parent(self, org: str, at: str) -> int:
        found = self._teams(org, f"there's no parent team {at} in {org}").get(at)
        if found is None:
            raise WriteRefused(f"there's no parent team {at} in {org}")
        return found.id

    def _named(self, org: str, at: str) -> str:
        """The slug GitHub gave the team treepos knows as `at`."""
        found = self._teams(org, f"team {at} in {org}").get(at)
        if found is None:
            raise WriteRefused(f"team {at} in {org}: there's no such team")
        return found.slug

    def _teams(self, org: str, what: str) -> dict[str, TeamData]:
        try:
            return by_name(self._api.teams(org))
        except (ApiError, TeamsClash) as error:
            raise WriteRefused(f"{what}: {error}") from error

    def _body(self, org: str, slug: str, changes: Mapping[str, object]) -> dict[str, object]:
        """An update's changes as GitHub's API takes them: a parent by its ID."""
        unknown = sorted(set(changes) - set(SETTINGS))
        if unknown:
            raise WriteRefused(f"team {slug}'s {', '.join(unknown)} can't be changed")
        body = {name: value for name, value in changes.items() if name != "parent"}
        if "parent" in changes:
            parent = changes["parent"]
            body["parent_team_id"] = None if parent is None else self._parent(org, str(parent))
        return body
