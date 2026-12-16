"""A GitHub team's diff: from the desired team and the live one, the operations to make them match.

Pure: it reads nothing and writes nothing. A provider setting is changed only where it's declared
and differs from what was read. Which live team a desired one is paired with, by slug
or a former name, is the reconciler's, and removing one nobody declares is in `order`.
"""

from treepos.github.team.model import Team
from treepos.github.team.operations import CreateTeam, TeamOperation, UpdateTeam
from treepos.github.team.own import OWN
from treepos.github.team.provider import PROVIDER
from treepos.github.team.seen import as_seen


def diff(desired: Team, live: Team | None) -> tuple[TeamOperation, ...]:
    if live is None:
        return (CreateTeam(desired),)
    changes = {f: getattr(desired, f) for f in OWN if getattr(desired, f) != getattr(live, f)}
    changes |= {
        f: wanted
        for f in PROVIDER
        if (wanted := getattr(desired, f)) is not None and wanted != getattr(live, f)
    }
    if not changes:
        return ()
    return (UpdateTeam(live.slug, changes=changes, expect=as_seen(live)),)
