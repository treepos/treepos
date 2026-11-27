"""A policy's checks across what it passes through: distinct, required, globs inside its ancestors',
and checks looser than theirs."""

from typing import Any

from tests.support.walk import built, written

from treepos.core.codes import Code
from treepos.core.paths import NodePath
from treepos.phases.compile.bounds import check_bounds

TEAMS: dict[str, Any] = {"handle": "teams", "match": {"kind": "team"}, "writable": ["*"]}
LISTS: dict[str, Any] = {"handle": "lists", "match": {"kind": "member_source/*"}, "writable": ["*"]}
DELEGATION: dict[str, Any] = {
    "handle": "delegation",
    "match": {"kind": "policy"},
    "writable": ["*"],
}


def policy(handle: str, child: dict[str, Any], *rules: dict[str, Any]) -> dict[str, Any]:
    return written("policy", handle, rules=list(rules), child=child)


def team(name: str, *members: str, **github: Any) -> dict[str, Any]:
    if members:
        listed = {
            "kind": "member_source/list",
            "version": "0.1.0",
            "spec": {"members": list(members)},
        }
        github = github | {"members": listed}
    return written("team", name, github={"name": name} | github)


def found(
    *teams: dict[str, Any], held: frozenset[NodePath] = frozenset()
) -> list[tuple[Code, str, str]]:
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
    return [(f.code, str(f.at), f.summary) for f in check_bounds(org, held)]


def codes(found_: list[tuple[Code, str, str]]) -> list[Code]:
    return [code for code, _, _ in found_]


def test_distinct_counts_the_values_at_its_path_across_every_match_below_nested_ones_too() -> None:
    members = LISTS | {"distinct": {"path": "members[]", "max": 1}}
    assert found(policy("p", team("devs", "will"), TEAMS, members)) == []
    assert found(policy("p", team("devs", "will", "ann"), TEAMS, members)) == [
        (
            Code.POLICY_VIOLATION,
            "spec.teams[0].spec.child",
            "2 values at members[] below policy p, by acme, whose rule lists allows at most 1",
        )
    ]


def test_a_required_rule_is_met_by_any_match_below_a_nested_one_too() -> None:
    required = {"handle": "a-list", "match": {"kind": "member_source/list"}, "required": True}
    assert found(policy("p", team("devs", "will"), TEAMS, LISTS, required)) == []
    keep_ops = {"handle": "keep-ops", "match": {"kind": "team", "handle": "ops"}, "required": True}
    assert found(policy("p", team("devs"), TEAMS, keep_ops)) == [
        (
            Code.POLICY_VIOLATION,
            "spec.teams[0].spec.child",
            "nothing below policy p, by acme, is what its rule keep-ops requires",
        )
    ]


def test_neither_is_checked_where_a_node_below_is_held_even_by_this_same_pass() -> None:
    keep_ops = {"handle": "keep-ops", "match": {"kind": "team", "handle": "ops"}, "required": True}
    held = frozenset({NodePath()})  # the node the walk puts these objects in
    assert found(policy("p", team("devs"), TEAMS, keep_ops), held=held) == []
    names_only = TEAMS | {"writable": ["github.name"]}
    refused = found(policy("p", team("devs", privacy="closed"), names_only, keep_ops))
    assert codes(refused) == [Code.POLICY_VIOLATION]  # the refused write, which holds acme
    assert "isn't writable" in refused[0][2]


def test_a_glob_lies_inside_every_ancestors_glob_at_the_same_path() -> None:
    def names(*globs: str) -> dict[str, Any]:
        return TEAMS | {"validate": [{"path": "github.name", "glob": list(globs)}]}

    inner = policy("inner", team("platform-data"), names("platform-data-*", "platform-data"))
    assert found(policy("outer", inner, names("platform-*", "platform"), DELEGATION)) == []
    wider = policy("inner", team("platform"), names("*"))
    assert (
        Code.POLICY_VIOLATION,
        "spec.teams[0].spec.child.spec.rules[0].validate[0]",
        "rule teams's glob * at github.name reaches outside rule teams of policy outer, by acme",
    ) in found(policy("outer", wider, names("platform-*", "platform"), DELEGATION))
    middle = policy("outer", wider, names("*"), DELEGATION)
    stacked = policy("top", middle, names("platform", "platform-*"), DELEGATION)
    assert any("policy top, by acme" in summary for _, _, summary in found(stacked))
    no_glob = TEAMS | {"validate": [{"path": "github.name", "in": ["platform"]}]}
    assert codes(found(policy("outer", wider, no_glob, DELEGATION))) == []


def test_a_check_no_tighter_than_an_ancestors_and_looser_on_one_keyword_adds_nothing() -> None:
    def privacy(**keywords: Any) -> dict[str, Any]:
        return TEAMS | {"validate": [{"path": "github.privacy", **keywords}]}

    def nested(inner: dict[str, Any], outer: dict[str, Any]) -> list[tuple[Code, str, str]]:
        child = policy("inner", team("devs", privacy="closed"), inner)
        return found(policy("outer", child, outer, DELEGATION))

    closed, either = privacy(const="closed"), privacy(**{"in": ["closed", "secret"]})
    assert (
        Code.REDUNDANT_RULES,
        "spec.teams[0].spec.child.spec.rules[0].validate[0]",
        "rule teams's check on github.privacy is looser than rule teams of policy outer, by acme,"
        " so adds nothing",
    ) in nested(either, closed)
    assert Code.REDUNDANT_RULES not in codes(nested(closed, either))
    with_glob = privacy(**{"in": ["closed", "secret"]}, glob=["c*"])
    assert Code.REDUNDANT_RULES not in codes(nested(with_glob, closed))  # glob may be tighter
