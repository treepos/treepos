"""`runner_secret/environment_secret`: the secret, by name."""

from treepos.framework.secret_name import SecretName
from treepos.kinds.runner_secret.spec import RunnerSecretSpec


class EnvironmentSecretSpec(RunnerSecretSpec):
    secret: SecretName
