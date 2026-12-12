"""How a team's operations depend on each other: through parents, each keyed `("team", slug)`.

A team is made or moved only once its parent is there, and nests (`nesting.py`); and changed only
once the parent it expects is there, such as one the plan renames first. A team is within its
parent, which GitHub deletes it with.
"""

from collections.abc import Sequence

from treepos.framework.object_type import Key
from treepos.framework.run import Run
from treepos.github.team.model import Team
from treepos.github.team.nesting import nests
from treepos.github.team.operations import CreateTeam, DeleteTeam, TeamOperation, UpdateTeam
from treepos.github.team.settings import as_seen
from treepos.github.team.slug import slug
from treepos.github.type_names import TEAM as TYPE_NAME


def needs(operation: TeamOperation) -> tuple[Key, ...]:
    match operation:
        case CreateTeam(team=Team(parent=str(parent))):
            return ((TYPE_NAME, parent),)
        case UpdateTeam(changes=changes, expect=expect):
            parents = (changes.get("parent"), expect.get("parent"))
            return tuple((TYPE_NAME, parent) for parent in parents if isinstance(parent, str))
        case _:
            return ()


def provides(operation: TeamOperation) -> tuple[Key, ...]:
    match operation:
        case CreateTeam(team=team):
            return ((TYPE_NAME, team.slug),)
        case UpdateTeam(changes={"name": str(name)}):
            return ((TYPE_NAME, slug(name)),)
        case UpdateTeam(slug=at, changes={"privacy": str(privacy)}) if nests(privacy):
            return ((TYPE_NAME, at),)
        case _:
            return ()


def within(team: Team) -> tuple[Key, ...]:
    return () if team.parent is None else ((TYPE_NAME, team.parent),)


def remove(live: Sequence[Team], run: Run) -> tuple[DeleteTeam, ...]:
    """Delete the live teams nobody declares, each expected as the plan saw it, ID and settings."""
    return tuple(DeleteTeam(team.slug, expect=as_seen(team)) for team in live)
