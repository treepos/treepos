"""`runner_secret/environment_secret`: a secret on the runner repo, by name."""

import pytest
from pydantic import ValidationError

from treepos.kinds.runner_secret.environment_secret.spec import EnvironmentSecretSpec


def test_a_secret_is_named() -> None:
    assert (
        EnvironmentSecretSpec.model_validate({"secret": "TREEPOS_TOKEN"}).secret == "TREEPOS_TOKEN"
    )


def test_a_secret_named_as_only_githubs_own_values_are_is_refused() -> None:
    with pytest.raises(ValidationError, match="starts with GITHUB_"):
        EnvironmentSecretSpec.model_validate({"secret": "GITHUB_TOKEN"})
