"""`member_source/list` 0.1: the members, by handle, and handles excluded from them."""

from treepos.framework.handle import Handle
from treepos.framework.sets import Set
from treepos.kinds.member_source.spec import MemberSourceSpec


class ListSpec(MemberSourceSpec):
    members: Set[Handle] = ()
    exclude: Set[Handle] = ()  # dropped from `members` wherever a part adds them
