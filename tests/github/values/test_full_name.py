"""A repo's full name, `owner/name`."""

import pytest

from treepos.github.values.full_name import full_name, owner_and_name


def test_a_full_name_is_the_owner_then_the_name() -> None:
    assert full_name("acme", "api") == "acme/api"


@pytest.mark.parametrize(
    ("repo", "split"),
    [("acme/api", ("acme", "api")), ("api", (None, "api")), ("/api", ("", "api"))],
    ids=["an owner", "none", "an empty one"],
)
def test_a_repos_name_says_its_owner_if_it_names_one(
    repo: str, split: tuple[str | None, str]
) -> None:
    assert owner_and_name(repo) == split
