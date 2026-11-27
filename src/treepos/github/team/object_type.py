"""The GitHub team as an object type: addressed by slug, and diffed, ordered and removed."""

from treepos.framework.object_type import ObjectType
from treepos.github.team.diff import diff
from treepos.github.team.follow import follow
from treepos.github.team.model import Team
from treepos.github.team.operations import TeamOperation
from treepos.github.team.order import needs, provides, remove

TEAM_TYPE = ObjectType[Team, TeamOperation](
    name="team",
    address=lambda team: team.slug,
    diff=diff,
    remove=remove,
    needs=needs,
    provides=provides,
    follow=follow,
)
