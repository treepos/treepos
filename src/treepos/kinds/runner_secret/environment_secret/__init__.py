"""`runner_secret/environment_secret`: a secret in the credential's environment on the runner
repo, which Actions hands to the job running in it."""

from treepos.framework.kind import Kind, Role
from treepos.kinds.runner_secret.environment_secret.spec import EnvironmentSecretSpec

RUNNER_SECRET_ENVIRONMENT_SECRET = Kind(
    name="runner_secret/environment_secret",
    role=Role.VALUE,
    spec=EnvironmentSecretSpec,
)
