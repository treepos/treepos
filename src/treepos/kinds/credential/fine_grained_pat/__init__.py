"""`credential/fine_grained_pat`: fine-grained personal access tokens of a machine account."""

from treepos.framework.kind import Kind, Role
from treepos.kinds.credential.fine_grained_pat.spec import FineGrainedPatSpec

CREDENTIAL_FINE_GRAINED_PAT = Kind(
    name="credential/fine_grained_pat",
    role=Role.VALUE,
    spec=FineGrainedPatSpec,
)
