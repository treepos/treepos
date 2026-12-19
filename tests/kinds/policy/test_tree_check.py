"""A policy's rule on itself: a unique handle, and nothing about how its entries overlap."""

from typing import Any

from tests.support.stub_kinds import kinds
from tests.support.trees import policy
from tests.support.walk import built, written

from treepos.core.codes import Code
from treepos.phases.compile.tree import check_tree

KINDS = kinds()


def team(handle: str) -> dict[str, Any]:
    return written("team", handle)


def checked(*teams: dict[str, Any]) -> list[tuple[Code, str, str]]:
    org, _ = built(written("organization", "acme", teams=list(teams)), KINDS)  # bounds aside
    assert org is not None
    return [
        (f.code, str(f.at), f.summary) for f in check_tree(org) if f.code is Code.DUPLICATE_ENTRY
    ]


def test_a_path_taken_out_may_cover_one_another_entry_names_without_an_error() -> None:
    named = {"handle": "names", "match": {"kind": "team"}, "writable": ["github.name"]}
    taken = {"handle": "none", "match": {"kind": "*"}, "writable": ["!github"]}
    own = {"handle": "own", "match": {"kind": "team"}, "writable": ["github.name", "!github"]}
    assert checked(policy("p", team("devs"), named, taken)) == []
    assert checked(policy("p", team("devs"), own)) == []


def test_a_policys_handle_is_unique_among_the_policies_of_its_node() -> None:
    found = checked(policy("p", team("devs")), policy("p", team("ops")))
    assert [(code, at) for code, at, _ in found] == [
        (Code.DUPLICATE_ENTRY, "spec.teams[0].handle"),
        (Code.DUPLICATE_ENTRY, "spec.teams[1].handle"),
    ]
    assert checked(policy("p", team("devs")), policy("q", team("ops"))) == []
