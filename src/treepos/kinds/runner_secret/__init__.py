"""`runner_secret`: where a credential's key is read from, at bootstrap, by the job that uses it."""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.runner_secret.spec_0_1 import RunnerSecretSpec0_1

RUNNER_SECRET = Kind(
    name="runner_secret",
    role=Role.CONTRACT,
    model=RunnerSecretSpec0_1,
    versions=(Version(line="0.1", spec=RunnerSecretSpec0_1),),
)
