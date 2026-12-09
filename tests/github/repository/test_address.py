"""Where a repo is in its org: under its name, as GitHub compares names."""

from tests.support.repo import MARKS, repo

from treepos.github.repository.address import address, by_address


def test_a_repo_is_under_its_name_as_github_compares_names_whatever_its_marks() -> None:
    assert address(repo("API")) == address(repo("api", marks=MARKS)) == "api"


def test_an_orgs_repos_are_each_under_its_name_as_read_by_the_tree() -> None:
    read = by_address([repo("API"), repo("web")], "812044")
    assert {at: (each.name, each.read_by) for at, each in read.items()} == {
        "api": ("API", "812044"),
        "web": ("web", "812044"),
    }
