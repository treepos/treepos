"""A variable's or a secret's name, as GitHub takes one."""

import pytest
from pydantic import TypeAdapter, ValidationError
from tests.support.json_schema import schema_takes

from treepos.framework.secret_name import SecretName

NAME = TypeAdapter[str](SecretName)


@pytest.mark.parametrize("name", ["TREEPOS_TOKEN", "_key", "key2"])
def test_a_name_is_letters_digits_and_underscores(name: str) -> None:
    assert NAME.validate_python(name) == name
    assert schema_takes(NAME, name)


@pytest.mark.parametrize("name", ["2KEY", "MY-KEY", "", "GITHUB_TOKEN", "github_key"])
def test_a_name_github_doesnt_take_is_refused(name: str) -> None:
    with pytest.raises(ValidationError, match="isn't a secret's name"):
        NAME.validate_python(name)
