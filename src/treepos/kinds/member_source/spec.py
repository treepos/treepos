"""What every member source is: a team's members, and who owns them."""

from treepos.framework.built import Built
from treepos.framework.spec import Spec
from treepos.kinds.people.registry import Registry


class MemberSourceSpec(Spec):
    """The contract's fields, of which there are none beyond the envelope's."""

    def accounts(self, org: Built, names: Registry) -> tuple[int, ...]:
        """The accounts of its members, in `org`, whose registry is `names`. Each implementation
        says how."""
        raise NotImplementedError
