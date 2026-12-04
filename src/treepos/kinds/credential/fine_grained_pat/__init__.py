"""`credential/fine_grained_pat`: fine-grained personal access tokens of a machine account."""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.credential.fine_grained_pat.spec_0_1 import FineGrainedPatSpec0_1

CREDENTIAL_FINE_GRAINED_PAT = Kind(
    name="credential/fine_grained_pat",
    role=Role.VALUE,
    model=FineGrainedPatSpec0_1,
    versions=(Version(line="0.1", spec=FineGrainedPatSpec0_1, contract="0.1"),),
)
