"""A team's privacy, with GitHub's default where it names none: secret, or closed under a parent,
as GitHub makes a team it isn't told about. It reads only the team's own fields, so a team's
privacy is what its own file says."""

from treepos.github.team.model import Privacy


def privacy(written: Privacy | None, *, parent: str | None) -> Privacy:
    """The privacy of a team that writes `written`, or none, under `parent`, or none."""
    return written or ("secret" if parent is None else "closed")
