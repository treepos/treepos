"""`team_access`: a team, by its GitHub name, and the role it holds on the repo, any GitHub has.
Custom roles arrive with a field of their own; until then a role that isn't GitHub's own is refused
as not a role."""

from treepos.framework.spec import Spec
from treepos.github.team.name import TeamName
from treepos.github.team_access.model import Role


class TeamAccessGitHub(Spec):
    team: TeamName
    role: Role


class TeamAccessSpec(Spec):
    github: TeamAccessGitHub
