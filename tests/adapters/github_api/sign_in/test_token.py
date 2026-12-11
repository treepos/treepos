"""A token, checked to be one before any HTTP library can quote it in an error."""

import pytest

from treepos.adapters.github_api.sign_in.token import token
from treepos.ports.sign_in import SignInError


def test_a_token_is_its_text_without_the_space_around_it() -> None:
    assert token("  ghp_abc\n", "the file") == "ghp_abc"


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        (" \n", "holds no token$"),
        ("ghp_a b", "holds no token: a token is one line, with no spaces"),
        ("ghp_a\nb", "holds no token: a token is one line"),
    ],
    ids=["blank", "a space", "two lines"],
)
def test_text_that_isnt_one_token_is_refused_naming_where_never_quoting_it(
    text: str, problem: str
) -> None:
    with pytest.raises(SignInError, match=f"the file {problem}") as raised:
        token(text, "the file")
    assert "ghp_a" not in str(raised.value)
