"""The name of a secret a key is read from: anything but the runner's own `GITHUB_` values."""

import pytest
from pydantic import TypeAdapter, ValidationError

from treepos.github.values.secret_name import SecretName

NAME = TypeAdapter[str](SecretName)


@pytest.mark.parametrize("name", ["TREEPOS_TOKEN", "_key", "key2", "2KEY", "MY-KEY"])
def test_a_name_is_taken_as_written(name: str) -> None:
    assert NAME.validate_python(name) == name


@pytest.mark.parametrize("name", ["GITHUB_TOKEN", "github_token", "GitHub_Sha"])
def test_a_name_starting_github_in_any_case_is_refused(name: str) -> None:
    with pytest.raises(ValidationError, match="starts with GITHUB_"):
        NAME.validate_python(name)
