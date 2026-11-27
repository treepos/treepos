"""How a team's operations depend on each other: through parents, keyed by slug.

A team is made or moved only once its parent is there, and changed only once the parent it
expects is, such as a parent the plan renames first. A parent removed takes its children with
it, as GitHub deletes them together.
"""

from collections.abc import Sequence

from treepos.github.team.diff import SETTINGS
from treepos.github.team.model import Team
from treepos.github.team.operations import CreateTeam, DeleteTeam, TeamOperation, UpdateTeam
from treepos.github.team.slug import slug


def needs(operation: TeamOperation) -> tuple[str, ...]:
    match operation:
        case CreateTeam(team=Team(parent=str(parent))):
            return (parent,)
        case UpdateTeam(changes=changes, expect=expect):
            return tuple(
                parent
                for parent in (changes.get("parent"), expect.get("parent"))
                if isinstance(parent, str)
            )
        case _:
            return ()


def provides(operation: TeamOperation) -> tuple[str, ...]:
    match operation:
        case CreateTeam(team=team):
            return (team.slug,)
        case UpdateTeam(changes={"name": str(name)}):
            return (slug(name),)
        case _:
            return ()


def remove(live: Sequence[Team]) -> tuple[DeleteTeam, ...]:
    """Delete the live teams nobody declares, each expected as the plan saw it, ID and settings.

    Only those whose parent isn't deleted too: GitHub deletes the rest with it.
    """
    gone = {team.slug for team in live}
    return tuple(_delete(team) for team in live if team.parent not in gone)


def _delete(team: Team) -> DeleteTeam:
    return DeleteTeam(team.slug, expect={"id": team.id} | {f: getattr(team, f) for f in SETTINGS})
