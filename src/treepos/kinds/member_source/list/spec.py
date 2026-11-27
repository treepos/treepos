"""`member_source/list` 0.1: the members, by handle, and handles excluded from them.

Members are planned once the people registry resolves handles to accounts. Until then a member
written is refused, so no plan drops one without saying so.
"""

from typing import Self

from pydantic import model_validator

from treepos.framework.handle import Handle
from treepos.framework.sets import Set
from treepos.kinds.member_source.spec import MemberSourceSpec


class ListSpec(MemberSourceSpec):
    members: Set[Handle] = ()
    exclude: Set[Handle] = ()  # dropped from `members` wherever a part adds them

    @model_validator(mode="after")
    def _members_wait_for_the_registry(self) -> Self:
        if self.members:
            raise ValueError(
                "members need the people registry, which isn't built yet: leave them out for now"
            )
        return self
