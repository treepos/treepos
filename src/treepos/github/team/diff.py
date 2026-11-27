"""A GitHub team's diff: from the desired team and the live one, the operations to make them match.

Pure: it reads nothing and writes nothing. Which live team a desired one is paired with, by slug
or a former name, and what happens to a live team nobody declares, are the reconciler's.
"""

from dataclasses import fields

from treepos.github.team.model import Team
from treepos.github.team.operations import CreateTeam, DeleteTeam, TeamOperation, UpdateTeam

SETTINGS = tuple(f.name for f in fields(Team) if f.name != "id")  # what config sets; GitHub sets id


def diff(desired: Team, live: Team | None) -> tuple[TeamOperation, ...]:
    if live is None:
        return (CreateTeam(desired),)
    changes = {f: getattr(desired, f) for f in SETTINGS if getattr(desired, f) != getattr(live, f)}
    if not changes:
        return ()
    # The ID too, so a team deleted and made again under the slug isn't changed in its place.
    expect = {"id": live.id} | {f: getattr(live, f) for f in changes}
    return (UpdateTeam(live.slug, changes=changes, expect=expect),)


def remove(live: Team) -> DeleteTeam:
    """Delete a live team, expecting it to be the one the plan saw."""
    return DeleteTeam(live.slug, expect={"id": live.id})
