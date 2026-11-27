"""`credential`: what the runner signs in as, and with: a capability handed to the adapters at
bootstrap, never a value in the tree, cache, lock or plan."""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.credential.spec import CredentialSpec

CREDENTIAL = Kind(
    name="credential",
    role=Role.CONTRACT,
    model=CredentialSpec,
    versions=(
        Version(
            line="0.1",
            spec=CredentialSpec,
            accepts={"keys.from": {"runner_secret": ("0.1",)}},
        ),
    ),
)
