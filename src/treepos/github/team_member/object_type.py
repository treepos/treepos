"""The team member as an object type: addressed by team and account, within its team."""

from treepos.framework.object_type import ObjectType
from treepos.github.team_member.address import address
from treepos.github.team_member.as_read import as_read
from treepos.github.team_member.describe import describe
from treepos.github.team_member.diff import diff
from treepos.github.team_member.follow import follow
from treepos.github.team_member.model import TeamMember
from treepos.github.team_member.operations import TeamMemberOperation
from treepos.github.team_member.order import needs, remove, within
from treepos.github.team_member.precondition import unmet
from treepos.github.team_member.read_back import read_back
from treepos.github.type_names import TEAM_MEMBER as TYPE_NAME

TEAM_MEMBER_TYPE = ObjectType[TeamMember, TeamMemberOperation](
    name=TYPE_NAME,
    address=address,
    diff=diff,
    remove=remove,
    describe=describe,
    read_back=read_back,
    as_read=as_read,
    unmet=unmet,
    needs=needs,
    follow=follow,
    within=within,
)
