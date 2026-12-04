"""A GitHub login: letters, digits and hyphens."""

import pytest
from pydantic import TypeAdapter, ValidationError
from tests.support.json_schema import schema_takes

from treepos.framework.login import Login

LOGIN = TypeAdapter[str](Login)


@pytest.mark.parametrize("login", ["acme", "acme-treepos", "Acme2", "a"])
def test_a_login_is_letters_digits_and_hyphens(login: str) -> None:
    assert LOGIN.validate_python(login) == login
    assert schema_takes(LOGIN, login)


@pytest.mark.parametrize("login", ["", "a b", "a_b", "a.b", "a/b"])
def test_anything_else_isnt_a_login(login: str) -> None:
    with pytest.raises(ValidationError, match="isn't a GitHub login"):
        LOGIN.validate_python(login)
    assert not schema_takes(LOGIN, login)
