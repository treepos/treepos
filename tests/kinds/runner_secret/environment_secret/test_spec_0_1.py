"""`runner_secret/environment_secret` 0.1: a secret on the runner repo, by name."""

from treepos.kinds.runner_secret.environment_secret.spec_0_1 import EnvironmentSecretSpec0_1


def test_a_secret_is_named() -> None:
    assert (
        EnvironmentSecretSpec0_1.model_validate({"secret": "TREEPOS_TOKEN"}).secret
        == "TREEPOS_TOKEN"
    )
