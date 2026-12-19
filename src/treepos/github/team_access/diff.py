"""A team's access's diff: a team with no access is granted its role, and one holding another
role has it changed."""

from treepos.github.team_access.model import TeamAccess
from treepos.github.team_access.operations import Change, Grant, TeamAccessOperation


def diff(desired: TeamAccess, live: TeamAccess | None) -> tuple[TeamAccessOperation, ...]:
    if live is None:
        return (Grant(desired.repo, desired.team, desired.role),)
    if live.role != desired.role:
        return (Change(live.repo, live.team, desired.role, expect=seen(live)),)
    return ()


def seen(live: TeamAccess) -> dict[str, object]:
    """What a change to `live` expects still holds: its role."""
    return {"role": live.role}
