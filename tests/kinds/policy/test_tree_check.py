"""A policy's rules on itself: handle or key, `!` covering no named path, and a unique handle."""

from typing import Any

from tests.support.walk import built, written

from treepos.core.codes import Code
from treepos.framework.tree import TreeContext
from treepos.phases.compile.tree import check_tree


def policy(handle: str, child: dict[str, Any], *rules: dict[str, Any]) -> dict[str, Any]:
    return written("policy", handle, rules=list(rules), child=child)


def team(name: str) -> dict[str, Any]:
    return written("team", name, github={"name": name})


def checked(*teams: dict[str, Any]) -> list[tuple[Code, str, str]]:
    org, findings = built(
        written(
            "organization",
            "acme",
            github={"login": "acme", "owners": ["will"]},
            break_glass=["will"],
            teams=list(teams),
        )
    )
    assert findings == []
    assert org is not None
    return [
        (f.code, str(f.at), f.summary)
        for f in check_tree(org)
        if f.code in (Code.POLICY_INVALID, Code.DUPLICATE_ENTRY)
    ]


def test_a_rule_matching_by_handle_and_by_key_is_invalid() -> None:
    rule = {"handle": "main", "match": {"kind": "team", "handle": "devs", "key": "main"}}
    assert checked(policy("p", team("devs"), rule)) == [
        (
            Code.POLICY_INVALID,
            "spec.teams[0].spec.rules[0].match",
            "rule main matches by handle and by key: an object has a handle, an entry a key",
        )
    ]


def test_a_path_taken_out_never_covers_one_another_entry_names_on_a_kind_both_match() -> None:
    named = {"handle": "names", "match": {"kind": "team"}, "writable": ["github.name"]}
    taken = {"handle": "none", "match": {"kind": "*"}, "writable": ["!github"]}
    assert checked(policy("p", team("devs"), named, taken)) == [
        (
            Code.POLICY_INVALID,
            "spec.teams[0].spec.rules[1].writable[0]",
            "!github covers github.name, which rule names names: write one or the other",
        )
    ]
    elsewhere = taken | {"match": {"kind": "repository"}}
    assert checked(policy("p", team("devs"), named, elsewhere)) == []
    own = {"handle": "own", "match": {"kind": "team"}, "writable": ["github.name", "!github"]}
    assert [at for _, at, _ in checked(policy("p", team("devs"), own))] == [
        "spec.teams[0].spec.rules[0].writable[1]"
    ]  # in its own rule too: `!` takes out what every rule of the policy makes writable


def test_a_policys_handle_is_unique_among_the_policies_of_its_node() -> None:
    found = checked(policy("p", team("devs")), policy("p", team("ops")))
    assert [(code, at) for code, at, _ in found] == [
        (Code.DUPLICATE_ENTRY, "spec.teams[0].handle"),
        (Code.DUPLICATE_ENTRY, "spec.teams[1].handle"),
    ]
    assert checked(policy("p", team("devs")), policy("q", team("ops"))) == []


def test_policies_are_found_in_the_tree_before_what_they_stand_around() -> None:
    org, _ = built(
        written(
            "organization",
            "acme",
            github={"login": "acme", "owners": ["will"]},
            break_glass=["will"],
            teams=[policy("p", team("devs"))],
        )
    )
    assert org is not None
    assert [b.placed.handle for b in TreeContext(tree=org).of_kind("policy")] == ["p"]
