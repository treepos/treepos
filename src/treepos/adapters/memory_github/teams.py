"""Teams in the in-memory GitHub, with GitHub's rules for them.

The rules are the teams contract's (tests/contracts/teams.py), which this keeps for tests and the
dry run: a slug names one team, a parent exists and never leads back, a nested team is closed and
so is its parent, a rename keeps the team, and deleting a team deletes its children. The account a
team is created as is made its maintainer. A team made with no description has an empty one, and
one made with no notification setting is notified, as GitHub makes them.
"""

from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import Any, assert_never

from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.github.team.model import Team
from treepos.github.team.operations import CreateTeam, DeleteTeam, TeamOperation, UpdateTeam
from treepos.github.team.provider import Notification
from treepos.github.team.settings import SETTINGS
from treepos.github.team_member.read_as import read_as
from treepos.ports.github import ReadError, WriteRefused

NOTIFIED: Notification = "notifications_enabled"  # a new team's, as GitHub makes one


class TeamsReader:
    def __init__(self, github: MemoryGitHub) -> None:
        self._github = github

    def read(self, org: str) -> Mapping[str, Team]:
        return dict(self._github.teams(org))


class TeamsWriter:
    def __init__(self, github: MemoryGitHub) -> None:
        self._github = github

    def run(self, org: str, operation: TeamOperation) -> None:
        try:
            teams = self._github.teams(org)
        except ReadError as error:
            raise WriteRefused(str(error)) from error
        match operation:
            case CreateTeam(team=team):
                made = replace(
                    team,
                    id=self._github.new_id(),
                    description=team.description or "",
                    notification_setting=team.notification_setting or NOTIFIED,
                )
                _create(teams, made)
                self._creator_joins(org, made)
            case UpdateTeam(slug=slug, changes=changes):
                _update(teams, _existing(teams, slug), changes)
            case DeleteTeam(slug=slug):
                _delete(teams, _existing(teams, slug))
            case _:
                assert_never(operation)

    def _creator_joins(self, org: str, team: Team) -> None:
        """The account the team was created as made its maintainer, as GitHub does, kept as it's
        read: an owner as a plain member."""
        creator = self._github.creator
        if creator is None or team.id is None:
            return
        member = self._github.members(org).get(creator)
        owner = member is not None and member.role == "owner"
        self._github.team_members(org)[(team.id, creator)] = read_as("maintainer", owner=owner)


def _existing(teams: Mapping[str, Team], slug: str) -> Team:
    if slug not in teams:
        raise WriteRefused(f"there's no team {slug}")
    return teams[slug]


def _create(teams: dict[str, Team], team: Team) -> None:
    if team.slug in teams:
        raise WriteRefused(f"a team named {teams[team.slug].name} already has the slug {team.slug}")
    _check_nesting(teams, team, children=())
    teams[team.slug] = team


def _update(teams: dict[str, Team], team: Team, changes: Mapping[str, Any]) -> None:
    if unknown := sorted(set(changes) - set(SETTINGS)):
        raise WriteRefused(f"a team's {', '.join(unknown)} can't be changed")
    changed = replace(team, **changes)
    children = [child for child in teams.values() if child.parent == team.slug]
    if changed.slug != team.slug and changed.slug in teams:
        raise WriteRefused(f"a team already has the slug {changed.slug}")
    _check_nesting(teams, changed, children)
    del teams[team.slug]
    teams[changed.slug] = changed
    for child in children:  # a rename keeps the team, so its children follow it
        teams[child.slug] = replace(child, parent=changed.slug)


def _delete(teams: dict[str, Team], team: Team) -> None:
    for child in [child for child in teams.values() if child.parent == team.slug]:
        _delete(teams, child)  # GitHub deletes a parent's children with it
    del teams[team.slug]


def _check_nesting(teams: Mapping[str, Team], team: Team, children: Sequence[Team]) -> None:
    if team.parent is not None and team.parent not in teams:
        raise WriteRefused(f"there's no parent team {team.parent}")
    if team.parent is not None and teams[team.parent].privacy == "secret":
        raise WriteRefused(f"the parent team {team.parent} is secret, so none can be under it")
    parent = team.parent
    while parent is not None:
        if parent == team.slug:
            raise WriteRefused(f"the parent team can't be {team.name} or a child of it")
        parent = teams[parent].parent if parent in teams else None
    if team.privacy == "secret" and (team.parent is not None or children):
        raise WriteRefused(f"{team.name} has a parent or a child, so it can't be secret")
