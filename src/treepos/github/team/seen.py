"""A team as a plan saw it: what a change to it expects still holds."""

from treepos.github.team.model import Team
from treepos.github.team.own import OWN
from treepos.github.team.provider import PROVIDER


def as_seen(team: Team) -> dict[str, object]:
    """What a change to the live `team` expects still holds: its ID, every setting of its own, and
    each provider setting read.

    The ID too, so a team deleted and made again under the slug isn't changed in its place.
    """
    seen: dict[str, object] = {"id": team.id}
    seen |= {name: getattr(team, name) for name in OWN}
    return seen | {name: v for name in PROVIDER if (v := getattr(team, name)) is not None}
