"""The org member as an object type: addressed by account ID, diffed, ordered and removed, but for
the runner's own account."""

from treepos.framework.object_type import ObjectType
from treepos.github.org_member.describe import describe
from treepos.github.org_member.diff import diff
from treepos.github.org_member.key import address
from treepos.github.org_member.model import OrgMember
from treepos.github.org_member.operations import OrgMemberOperation
from treepos.github.org_member.order import provides, remove
from treepos.github.org_member.precondition import unmet
from treepos.github.org_member.read_back import read_back
from treepos.github.org_member.spare import spare
from treepos.github.type_names import ORG_MEMBER as TYPE_NAME

ORG_MEMBER_TYPE = ObjectType[OrgMember, OrgMemberOperation](
    name=TYPE_NAME,
    address=lambda member: address(member.account),
    diff=diff,
    remove=remove,
    describe=describe,
    read_back=read_back,
    unmet=unmet,
    provides=provides,
    spare=spare,
)
