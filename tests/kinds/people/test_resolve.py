"""Handles in config read through the registry: retired ones dropped, unknown ones errors."""

from tests.support.walk import built, written

from treepos.core.paths import FieldPath
from treepos.kinds.people.registry import registry
from treepos.kinds.people.resolve import unresolved

PEOPLE, _ = built(
    written(
        "people",
        "acme-people",
        accounts=[written("account", "alice", host="github.com", id=1)],
        retired=[written("account", "hank", host="github.com", id=9)],
    )
)


def member_at(index: int) -> FieldPath:
    return FieldPath(("members", index))


def found(handles: list[str], quiet: frozenset[str] = frozenset()) -> list[tuple[str, str]]:
    assert PEOPLE is not None
    names = registry(PEOPLE, "github.com")
    return [
        (p.code.value, str(p.at))
        for p in unresolved(names, handles, member_at, host="github.com", quiet=quiet)
    ]


def test_a_handle_naming_an_account_is_resolved() -> None:
    assert found(["alice"]) == []


def test_a_retired_handle_is_a_warning_and_an_unknown_one_an_error_each_where_written() -> None:
    assert found(["alice", "hank", "zed"]) == [
        ("retired_handle_used", "members[1]"),
        ("people_binding_invalid", "members[2]"),
    ]


def test_a_quiet_retired_handle_is_left_to_whatever_reports_it() -> None:
    assert found(["hank"], quiet=frozenset({"hank"})) == []
