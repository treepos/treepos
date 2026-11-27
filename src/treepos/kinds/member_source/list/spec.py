"""`member_source/list` 0.1: the members, by handle, and handles excluded from them.

Each is read through the org's people registry, which its tree check does. Members built from
parts in several files come with lists built from parts.
"""

from treepos.framework.handle import Handle
from treepos.framework.sets import Set
from treepos.kinds.member_source.spec import MemberSourceSpec


class ListSpec(MemberSourceSpec):
    members: Set[Handle] = ()
    exclude: Set[Handle] = ()  # dropped from `members` wherever a part adds them
