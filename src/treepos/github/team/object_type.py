"""The GitHub team as an object type: addressed by slug, diffed and removed as GitHub does."""

from treepos.framework.object_type import ObjectType
from treepos.github.team.diff import diff, remove
from treepos.github.team.model import Team
from treepos.github.team.operations import TeamOperation

TEAM_TYPE = ObjectType[Team, TeamOperation](
    name="team", address=lambda team: team.slug, diff=diff, remove=remove
)
