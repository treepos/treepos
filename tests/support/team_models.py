"""GitHub teams as tests that walk the shipped team type build them: closed and top-level unless a
test says otherwise, so a test writes only what it's about. A written `team` object is
`tests.support.trees.team`'s."""

from treepos.core.paths import NodePath
from treepos.framework.tree import Wanted
from treepos.github.team.model import Privacy, Team
from treepos.github.team.object_type import TEAM_TYPE


def team_model(
    name: str, *, privacy: Privacy = "closed", parent: str | None = None, id: int | None = None
) -> Team:
    """A team as GitHub keeps it: closed, with no parent, unless given."""
    return Team(name=name, privacy=privacy, parent=parent, id=id)


def wanted_team(
    name: str,
    node: NodePath,
    *,
    privacy: Privacy = "closed",
    parent: str | None = None,
    former: tuple[str, ...] = (),
) -> Wanted[Team]:
    """What a team in `node` wants of GitHub: a closed, top-level team unless given, and the
    addresses it may still be under."""
    return Wanted(TEAM_TYPE, team_model(name, privacy=privacy, parent=parent), node, former)
