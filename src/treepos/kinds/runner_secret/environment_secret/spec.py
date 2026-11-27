"""`runner_secret/environment_secret` 0.1: the secret, by name."""

from treepos.framework.secret_name import SecretName
from treepos.kinds.runner_secret.spec import RunnerSecretSpec


class EnvironmentSecretSpec(RunnerSecretSpec):
    secret: SecretName
