"""A team operation's precondition, against the live teams.

A create needs its slug free; a change needs the team its plan saw, ID and every value it read,
so a team deleted and made again under the slug, or edited since, doesn't meet it. That a rename's
new slug is free, or a parent still there, the plan format doesn't list: GitHub refuses the write.
"""

from collections.abc import Mapping

from treepos.github.team.model import Team
from treepos.github.team.operations import CreateTeam, DeleteTeam, TeamOperation, UpdateTeam


def unmet(operation: TeamOperation, live: Mapping[str, Team]) -> str | None:
    """Why `operation` can't be written now, or none if it can; `live` is the teams by slug."""
    match operation:
        case CreateTeam(team=team):
            return f"a team already has the slug {team.slug}" if team.slug in live else None
        case UpdateTeam(slug=slug, expect=expect) | DeleteTeam(slug=slug, expect=expect):
            if slug not in live:
                return f"there's no team {slug} now"
            team = live[slug]
            for name, expected in expect.items():
                if (now := getattr(team, name)) != expected:
                    return f"{slug}'s {name} is {now} now, not {expected}"
            return None
