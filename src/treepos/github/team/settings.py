"""A team's settings, the ones config sets, and the team as a plan saw it."""

from dataclasses import fields

from treepos.github.team.model import Team

SETTINGS = tuple(f.name for f in fields(Team) if f.name != "id")  # what config sets; GitHub sets id


def as_seen(team: Team) -> dict[str, object]:
    """What a change to the live `team` expects still holds: its ID, and every setting.

    The ID too, so a team deleted and made again under the slug isn't changed in its place.
    """
    seen: dict[str, object] = {"id": team.id}
    return seen | {name: getattr(team, name) for name in SETTINGS}
