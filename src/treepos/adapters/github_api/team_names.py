"""An org's teams as treepos knows them: each by the slug it derives from the team's name, and
named to GitHub's API by the slug GitHub gave it, which isn't always the name's (research's
notes/teams): a team named `Engineering` may have the slug `engineering-1`.

Two teams whose names give one slug can't be told apart, so they're a `TeamsClash`, never one of
them.
"""

from collections.abc import Iterable

from treepos.adapters.github_api.api.teams import TeamData
from treepos.github.team.slug import slug


class TeamsClash(Exception):
    """Two of an org's teams treepos would know as one."""


def by_name(listed: Iterable[TeamData]) -> dict[str, TeamData]:
    """`listed`, each by the slug treepos derives from its name."""
    teams: dict[str, TeamData] = {}
    for team in listed:
        at = slug(team.name)
        if at in teams:
            raise TeamsClash(f"teams {teams[at].name} and {team.name} are both {at} to treepos")
        teams[at] = team
    return teams
