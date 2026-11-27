"""`runner_secret`: where a credential's key is read from, at bootstrap, by the job that uses it."""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.runner_secret.spec import RunnerSecretSpec

RUNNER_SECRET = Kind(
    name="runner_secret",
    role=Role.CONTRACT,
    model=RunnerSecretSpec,
    versions=(Version(line="0.1", spec=RunnerSecretSpec),),
)
