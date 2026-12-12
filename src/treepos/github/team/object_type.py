"""The GitHub team as an object type: addressed by slug, and diffed, ordered and removed."""

from treepos.framework.object_type import ObjectType
from treepos.github.team.alongside import alongside
from treepos.github.team.as_parent import as_parent
from treepos.github.team.describe import describe
from treepos.github.team.diff import diff
from treepos.github.team.follow import follow
from treepos.github.team.model import Team
from treepos.github.team.operations import TeamOperation
from treepos.github.team.order import needs, provides, remove, within
from treepos.github.team.precondition import unmet
from treepos.github.team.read_back import read_back
from treepos.github.type_names import TEAM as TYPE_NAME

TEAM_TYPE = ObjectType[Team, TeamOperation](
    name=TYPE_NAME,
    address=lambda team: team.slug,
    diff=diff,
    remove=remove,
    describe=describe,
    read_back=read_back,
    unmet=unmet,
    needs=needs,
    provides=provides,
    follow=follow,
    within=within,
    as_parent=as_parent,
    alongside=alongside,
)
