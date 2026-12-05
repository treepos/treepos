"""`account`: a handle bound to one account on one host, by GitHub's ID."""

from treepos.framework.kind import Kind, Role
from treepos.kinds.account.spec import AccountSpec

ACCOUNT = Kind(
    name="account",
    role=Role.OBJECT,
    spec=AccountSpec,
)
