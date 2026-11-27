"""A team member operation's precondition, re-checked against the team's members before writing.

An addition needs them not in the team; a change needs them as its plan saw them. That the team
is there, or they're in the org, the plan format doesn't list: GitHub refuses the write, which
apply reports.
"""

from collections.abc import Mapping

from treepos.github.team_member.address import address
from treepos.github.team_member.model import TeamMember
from treepos.github.team_member.operations import Add, Demote, Remove, TeamMemberOperation


def unmet(operation: TeamMemberOperation, live: Mapping[str, TeamMember]) -> str | None:
    """Why `operation` can't be written now, or none if it can; `live` is by address."""
    who = f"account {operation.account}"
    member = live.get(address(TeamMember(operation.team, operation.account)))
    match operation:
        case Add(team=team):
            return None if member is None else f"{who} is in team {team} already"
        case Demote(team=team, expect=expect) | Remove(team=team, expect=expect):
            if member is None:
                return f"{who} isn't in team {team} now"
            for name, expected in expect.items():
                if (now := getattr(member, name)) != expected:
                    return f"{who}'s {name} in team {team} is {now} now, not {expected}"
            return None
