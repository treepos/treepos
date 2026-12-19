"""`team_access`: the role one team holds on a repo; an entry, its key its team, compared by slug,
as GitHub compares team names."""

from treepos.framework.kind import Kind, Role
from treepos.github.team.slug import slug
from treepos.kinds.team_access.spec import TeamAccessSpec
from treepos.kinds.team_access.tree_check import tree_check


def _team(spec: TeamAccessSpec) -> str:
    return spec.github.team


TEAM_ACCESS = Kind(
    name="team_access",
    role=Role.ENTRY,
    spec=TeamAccessSpec,
    key=_team,
    compared=slug,
    tree_check=tree_check,
)
