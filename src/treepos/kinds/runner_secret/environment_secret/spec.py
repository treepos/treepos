"""`runner_secret/environment_secret`: the secret, by name."""

from treepos.github.values.secret_name import SecretName
from treepos.kinds.runner_secret.spec import RunnerSecretSpec


class EnvironmentSecretSpec(RunnerSecretSpec):
    secret: SecretName

    def job_secret(self) -> str:
        return self.secret
