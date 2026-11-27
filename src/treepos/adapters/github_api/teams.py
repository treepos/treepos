"""Teams over GitHub's API: an org's teams read into the model, and each operation written.

The reader reads what its token may see: a token that isn't an owner's sees no secret team, so the
credential is what ensures a read is the org's whole; its checks come with the credential's kind.
A failed read is a `ReadError`, never an org with no teams. GitHub names a parent by its ID, so a
create or a move looks the parent's up by slug first. A write GitHub refuses, or whose answer
never came, so that it may or may not have been made, is a `WriteRefused` naming the team; the
next plan reads what's there.
"""

from collections.abc import Callable, Mapping
from typing import assert_never

from treepos.adapters.github_api.api import ApiError, TeamsApi
from treepos.github.team.model import PRIVACIES, Team
from treepos.github.team.operations import CreateTeam, DeleteTeam, TeamOperation, UpdateTeam
from treepos.github.team.settings import SETTINGS
from treepos.ports.github import ReadError, WriteRefused


class TeamsReader:
    def __init__(self, api: TeamsApi) -> None:
        self._api = api

    def read(self, org: str) -> Mapping[str, Team]:
        try:
            listed = self._api.teams(org)
        except ApiError as error:
            raise ReadError(f"{org}'s teams can't be read: {error}") from error
        teams: dict[str, Team] = {}
        for each in listed:
            if each.privacy not in PRIVACIES:
                raise ReadError(f"{org}'s team {each.slug} has a privacy treepos doesn't know")
            teams[each.slug] = Team(each.name, each.privacy, each.parent, each.id)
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
                        org, name=team.name, privacy=team.privacy, parent_id=parent
                    ),
                )
            case UpdateTeam(slug=slug, changes=changes):
                body = self._body(org, slug, changes)
                self._write(org, slug, lambda: self._api.update_team(org, slug, body))
            case DeleteTeam(slug=slug):
                self._write(org, slug, lambda: self._api.delete_team(org, slug))
            case _:
                assert_never(operation)

    def _write(self, org: str, slug: str, write: Callable[[], None]) -> None:
        try:
            write()
        except ApiError as error:
            raise WriteRefused(f"team {slug} in {org}: {error}") from error

    def _parent(self, org: str, slug: str) -> int:
        try:
            return self._api.team_id(org, slug)
        except ApiError as error:
            raise WriteRefused(f"there's no parent team {slug} in {org}: {error}") from error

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
