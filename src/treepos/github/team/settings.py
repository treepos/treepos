"""A team's settings, the ones config sets, and the team as a plan saw it."""

from dataclasses import fields

from treepos.github.team.model import Team
from treepos.github.team.provider import PROVIDER

SETTINGS = tuple(f.name for f in fields(Team) if f.name != "id")  # what config sets; GitHub sets id
OWN = tuple(name for name in SETTINGS if name not in PROVIDER)  # set always; the rest, if declared


def as_seen(team: Team) -> dict[str, object]:
    """What a change to the live `team` expects still holds: its ID, every setting of its own, and
    each provider setting read.

    The ID too, so a team deleted and made again under the slug isn't changed in its place.
    """
    seen: dict[str, object] = {"id": team.id}
    seen |= {name: getattr(team, name) for name in OWN}
    return seen | {name: v for name in PROVIDER if (v := getattr(team, name)) is not None}
