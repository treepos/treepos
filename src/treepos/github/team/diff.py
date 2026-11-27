"""A GitHub team's diff: from the desired team and the live one, the operations to make them match.

Pure: it reads nothing and writes nothing. Which live team a desired one is paired with, by slug
or a former name, is the reconciler's, and removing one nobody declares is in `order`.
"""

from treepos.github.team.model import Team
from treepos.github.team.operations import CreateTeam, TeamOperation, UpdateTeam
from treepos.github.team.settings import SETTINGS, as_seen


def diff(desired: Team, live: Team | None) -> tuple[TeamOperation, ...]:
    if live is None:
        return (CreateTeam(desired),)
    changes = {f: getattr(desired, f) for f in SETTINGS if getattr(desired, f) != getattr(live, f)}
    if not changes:
        return ()
    return (UpdateTeam(live.slug, changes=changes, expect=as_seen(live)),)
