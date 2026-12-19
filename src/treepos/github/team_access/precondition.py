"""A team's access operation's precondition, against the teams' access to the repos: a grant needs
the team without access to the repo, and a change or removal needs its role as its plan saw it."""

from collections.abc import Mapping

from treepos.github.team_access.address import address
from treepos.github.team_access.model import TeamAccess
from treepos.github.team_access.operations import Change, Grant, Revoke, TeamAccessOperation


def unmet(operation: TeamAccessOperation, live: Mapping[str, TeamAccess]) -> str | None:
    """Why `operation` can't be written now, or none if it can; `live` is by address."""
    who = f"team {operation.team} on {operation.repo}"
    found = live.get(address(TeamAccess(operation.repo, operation.team, "read")))
    match operation:
        case Grant():
            return None if found is None else f"{who} has access already"
        case Change(expect=expect) | Revoke(expect=expect):
            if found is None:
                return f"{who} has no access now"
            for name, expected in expect.items():
                if (now := getattr(found, name)) != expected:
                    return f"{who} has the {name} {now} now, not {expected}"
            return None
