"""The name of a secret a key is read from: anything but GitHub's own `GITHUB_` values."""

import pytest

from treepos.github.values.secret_name import secret_name


@pytest.mark.parametrize("name", ["TREEPOS_TOKEN", "_key", "key2", "2KEY", "MY-KEY"])
def test_a_name_is_taken_as_written(name: str) -> None:
    assert secret_name(name) == name


@pytest.mark.parametrize("name", ["GITHUB_TOKEN", "github_token", "GitHub_Sha"])
def test_a_name_starting_github_in_any_case_is_refused(name: str) -> None:
    with pytest.raises(ValueError, match="starts with GITHUB_"):
        secret_name(name)
