"""`credential`: what the runner signs in as, and with: a capability handed to the adapters at
bootstrap, never a value in the tree, cache, lock or plan."""

from treepos.framework.kind import Kind, Role
from treepos.kinds.credential.spec import CredentialSpec

CREDENTIAL = Kind(
    name="credential",
    role=Role.CONTRACT,
    spec=CredentialSpec,
)
