"""The registry a test writes: one that builds, with the accounts the test names."""

from tests.support.people import account, people
from tests.support.walk import built_ok
from treepos.kinds.people.registry import registry


def test_an_account_is_on_github_com_unless_its_spec_says_another_host() -> None:
    assert account("bob", 3)["spec"] == {"host": "github.com", "id": 3}
    assert account("bob", 3, host="ghes.acme.internal")["spec"]["host"] == "ghes.acme.internal"


def test_the_registry_a_test_writes_builds_and_names_the_accounts_the_module_says() -> None:
    names = registry(built_ok(people()), "github.com")
    assert [names.account(h) for h in ("will", "alice", "ally", "bob")] == [1, 2, 2, 3]
    assert (names.account("hank"), names.retired("hank")) == (None, True)


def test_the_accounts_a_test_gives_replace_the_modules_not_add_to_them() -> None:
    names = registry(built_ok(people([account("zed", 5)], retired=[])), "github.com")
    assert [names.account(h) for h in ("zed", "will")] == [5, None]
    assert names.retired("hank") is False
