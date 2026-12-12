"""`account`: a handle bound to one GitHub account, by its ID."""

from treepos.framework.kind import Kind, Role
from treepos.kinds.account.spec import AccountSpec

ACCOUNT = Kind(
    name="account",
    role=Role.OBJECT,
    spec=AccountSpec,
)
