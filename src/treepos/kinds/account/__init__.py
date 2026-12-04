"""`account`: a handle bound to one account on one host, by GitHub's ID."""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.account.spec_0_1 import AccountSpec0_1

ACCOUNT = Kind(
    name="account",
    role=Role.OBJECT,
    model=AccountSpec0_1,
    versions=(Version(line="0.1", spec=AccountSpec0_1),),
)
