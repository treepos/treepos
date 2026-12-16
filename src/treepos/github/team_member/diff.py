"""A team member's diff: someone not in the team is added, and a maintainer wanted as a plain
member made one. One wanted as a maintainer is left as GitHub has them, since no write treepos
makes promotes anyone. Someone pending is in the team already: they're left to accept."""

from treepos.github.team_member.model import TeamMember
from treepos.github.team_member.operations import Add, Demote, TeamMemberOperation


def diff(desired: TeamMember, live: TeamMember | None) -> tuple[TeamMemberOperation, ...]:
    if live is None:
        return (Add(desired.team, desired.account),)
    if live.role == "maintainer" and desired.role == "member":
        return (Demote(live.team, live.account, expect=seen(live)),)
    return ()


def seen(live: TeamMember) -> dict[str, object]:
    """What a change to `live` expects still holds: its role."""
    return {"role": live.role}
