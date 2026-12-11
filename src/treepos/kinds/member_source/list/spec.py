"""`member_source/list`: the members, by handle, and handles excluded from them.

Each is read through the org's people registry, which its tree check does. Its members are those
its org keeps of what it names and excludes (`organization/people.py`). Members built from parts
in several files come with lists built from parts.
"""

from treepos.framework.built import Built
from treepos.framework.handle import Handle
from treepos.framework.sets import Set
from treepos.kinds.member_source.spec import MemberSourceSpec
from treepos.kinds.organization.people import list_members
from treepos.kinds.people.registry import Registry


class ListSpec(MemberSourceSpec):
    members: Set[Handle] = ()
    exclude: Set[Handle] = ()  # dropped from `members` wherever a part adds them

    def accounts(self, org: Built, names: Registry) -> tuple[int, ...]:
        return list_members(org, names, self.members, self.exclude)
