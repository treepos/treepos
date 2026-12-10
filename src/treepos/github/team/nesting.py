"""GitHub's rule for nesting teams: a team is under a parent, or has one under it, only while it's
closed, as GitHub nests no secret team. So a team GitHub isn't told the privacy of is secret alone
and closed under a parent. That default reads only the team's own fields, so a team's privacy is
what its own file says."""

from treepos.github.team.model import Privacy

NESTS: Privacy = "closed"  # the privacy a parent, and a team under one, has


def nests(privacy: str) -> bool:
    """Whether a team of `privacy` can be a parent, or be under one."""
    return privacy == NESTS


def privacy(written: Privacy | None, *, parent: str | None) -> Privacy:
    """The privacy of a team that writes `written`, or none, under `parent`, or none."""
    return written or ("secret" if parent is None else NESTS)
