"""`runner_secret/environment_secret`: a secret in the credential's environment on the runner
repo, which Actions hands to the job running in it."""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.runner_secret.environment_secret.spec_0_1 import EnvironmentSecretSpec0_1

RUNNER_SECRET_ENVIRONMENT_SECRET = Kind(
    name="runner_secret/environment_secret",
    role=Role.VALUE,
    model=EnvironmentSecretSpec0_1,
    versions=(Version(line="0.1", spec=EnvironmentSecretSpec0_1, contract="0.1"),),
)
