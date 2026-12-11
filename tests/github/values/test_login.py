"""A GitHub login: letters, digits and hyphens."""

import pytest
from pydantic import TypeAdapter, ValidationError

from treepos.github.values.login import Login, same_login

LOGIN = TypeAdapter[str](Login)


@pytest.mark.parametrize("login", ["acme", "acme-treepos", "Acme2", "a"])
def test_a_login_is_letters_digits_and_hyphens(login: str) -> None:
    assert LOGIN.validate_python(login) == login


@pytest.mark.parametrize("login", ["", "a b", "a_b", "a.b", "a/b"])
def test_anything_else_isnt_a_login(login: str) -> None:
    with pytest.raises(ValidationError, match="isn't a GitHub login"):
        LOGIN.validate_python(login)


def test_two_logins_in_different_case_are_one_account() -> None:
    assert same_login("Acme", "acme")
    assert not same_login("acme", "acme-2")
