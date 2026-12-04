"""A repo's name, in GitHub's syntax as community sources report it."""

import pytest
from pydantic import TypeAdapter, ValidationError
from tests.support.json_schema import schema_takes

from treepos.framework.repo_name import RepoName

NAME = TypeAdapter[str](RepoName)


@pytest.mark.parametrize("name", ["platform-api", "a", "Platform_API.v2", "-x-", "a" * 100])
def test_a_repo_name_is_ascii_letters_digits_and_dot_hyphen_underscore(name: str) -> None:
    assert NAME.validate_python(name) == name
    assert schema_takes(NAME, name)


@pytest.mark.parametrize(
    "name", ["", ".", "..", "a b", "caf\u00e9", "a/b", "a" * 101, "tools.git", "tools.GIT"]
)
def test_anything_else_isnt_a_repo_name(name: str) -> None:
    with pytest.raises(ValidationError, match="isn't a repo name"):
        NAME.validate_python(name)
