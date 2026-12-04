"""`runner_secret/environment_secret` 0.1: the secret, by name."""

from treepos.framework.secret_name import SecretName
from treepos.kinds.runner_secret.spec_0_1 import RunnerSecretSpec0_1


class EnvironmentSecretSpec0_1(RunnerSecretSpec0_1):
    secret: SecretName
