"""Where a repo is in its org: under its name, as GitHub compares names."""

from tests.support.repo import MARKS, repo

from treepos.github.repository.address import address, by_address


def test_a_repo_is_under_its_name_as_github_compares_names_whatever_its_marks() -> None:
    assert address(repo("API")) == address(repo("api", marks=MARKS)) == "api"


def test_an_orgs_repos_are_each_under_its_name() -> None:
    read = by_address([repo("API"), repo("web")])
    assert {at: each.name for at, each in read.items()} == {"api": "API", "web": "web"}
