"""A team's access to a repo as an object type: addressed by repo and team, within both."""

from treepos.framework.object_type import ObjectType
from treepos.github.team_access.address import address
from treepos.github.team_access.describe import describe
from treepos.github.team_access.diff import diff
from treepos.github.team_access.follow import follow
from treepos.github.team_access.model import TeamAccess
from treepos.github.team_access.operations import TeamAccessOperation
from treepos.github.team_access.order import needs, remove, within
from treepos.github.team_access.precondition import unmet
from treepos.github.team_access.read_back import read_back
from treepos.github.type_names import TEAM_ACCESS as TYPE_NAME

TEAM_ACCESS_TYPE = ObjectType[TeamAccess, TeamAccessOperation](
    name=TYPE_NAME,
    address=address,
    diff=diff,
    remove=remove,
    describe=describe,
    read_back=read_back,
    unmet=unmet,
    needs=needs,
    follow=follow,
    within=within,
)
