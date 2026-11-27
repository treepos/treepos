"""`account`: a handle bound to one account on one host, by GitHub's ID."""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.account.spec import AccountSpec

ACCOUNT = Kind(
    name="account",
    role=Role.OBJECT,
    model=AccountSpec,
    versions=(Version(line="0.1", spec=AccountSpec),),
)
