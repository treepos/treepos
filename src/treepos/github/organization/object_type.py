"""The org as an object type: one per org, read for what GitHub says of it, such as its plan,
changed where its settings differ, and never removed."""

from treepos.framework.object_type import ObjectType
from treepos.github.organization.describe import describe
from treepos.github.organization.diff import diff, remove
from treepos.github.organization.model import ADDRESS, Org
from treepos.github.organization.notice import notice
from treepos.github.organization.operations import OrgOperation
from treepos.github.organization.precondition import unmet
from treepos.github.organization.read_back import read_back
from treepos.github.type_names import ORGANIZATION as TYPE_NAME

ORG_TYPE = ObjectType[Org, OrgOperation](
    name=TYPE_NAME,
    address=lambda _: ADDRESS,
    diff=diff,
    remove=remove,
    describe=describe,
    read_back=read_back,
    unmet=unmet,
    notice=notice,
)
