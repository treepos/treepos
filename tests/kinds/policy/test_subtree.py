"""A policy's checks across what it passes through: distinct and required, and never a check
weighed against an ancestor's."""

from typing import Any

from tests.support.org import organization
from tests.support.trees import DELEGATION, policy, team
from tests.support.walk import built_ok, written

from treepos.catalogue import CATALOGUE
from treepos.core.codes import Code, Effect
from treepos.core.paths import NodePath
from treepos.phases.compile.bounds import check_subtree_bounds
from treepos.phases.compile.walk import build

TEAMS: dict[str, Any] = {"handle": "teams", "match": {"kind": "team"}, "writable": ["*"]}
LISTS: dict[str, Any] = {"handle": "lists", "match": {"kind": "member_source/*"}, "writable": ["*"]}


def found(*teams: dict[str, Any]) -> list[tuple[Code, str, str]]:
    """Each finding an org of `teams` makes as compile checks it."""
    return found_in(organization(teams=list(teams)))


def found_in(org: dict[str, Any]) -> list[tuple[Code, str, str]]:
    """Each finding `org` makes as compile checks it: as each object is read, then across each
    subtree, knowing the nodes those hold."""
    walked = build(org, catalogue=CATALOGUE, within=NodePath(), file_node=NodePath())
    assert walked.value is not None
    held = frozenset(f.node for f in walked.findings if f.effect is Effect.NODE)
    findings = (*walked.findings, *check_subtree_bounds(walked.value, held))
    return [(f.code, str(f.at), f.summary) for f in findings]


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


def test_an_ancestors_distinct_still_holds_where_a_policy_below_allows_more() -> None:
    five = LISTS | {"distinct": {"path": "members[]", "max": 5}}
    one = LISTS | {"distinct": {"path": "members[]", "max": 1}}
    inner = policy("inner", team("devs", "will", "ann"), TEAMS, five)
    assert found(policy("outer", inner, TEAMS, one, DELEGATION)) == [
        (
            Code.POLICY_VIOLATION,
            "spec.teams[0].spec.child.spec.child",
            "2 values at members[] below policy outer, by acme, whose rule lists allows at most 1",
        )
    ]


def test_distinct_counts_the_values_of_every_object_below_together() -> None:
    config = written(
        "repository_config", "platform", teams=[team("devs", "will"), team("ops", "ann")]
    )
    platform = written("repository", "platform", github={"name": "platform"}, config=config)
    everything = {"handle": "all", "match": {"kind": "*"}, "writable": ["*"]}
    one = {
        "handle": "lists",
        "match": {"kind": "member_source/*"},
        "distinct": {"path": "members[]", "max": 1},
    }
    assert found_in(organization(repositories=[policy("p", platform, everything, one)])) == [
        (
            Code.POLICY_VIOLATION,
            "spec.repositories[0].spec.child",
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


def test_an_ancestors_required_rule_still_holds_where_a_policy_below_requires_nothing() -> None:
    keep_ops = {"handle": "keep-ops", "match": {"kind": "team", "handle": "ops"}, "required": True}
    inner = policy("inner", team("devs"), TEAMS)
    assert found(policy("outer", inner, TEAMS, keep_ops, DELEGATION)) == [
        (
            Code.POLICY_VIOLATION,
            "spec.teams[0].spec.child.spec.child",
            "nothing below policy outer, by acme, is what its rule keep-ops requires",
        )
    ]


def test_a_rule_requiring_and_denying_a_match_fails_with_or_without_one() -> None:
    both = {"handle": "ops", "match": {"kind": "team", "handle": "ops"}, "required": True}
    both |= {"deny": True}
    assert found(policy("p", team("devs"), TEAMS, both)) == [
        (
            Code.POLICY_VIOLATION,
            "spec.teams[0].spec.child",
            "nothing below policy p, by acme, is what its rule ops requires",
        )
    ]
    assert found(policy("p", team("ops"), TEAMS, both)) == [
        (
            Code.POLICY_VIOLATION,
            "spec.teams[0].spec.child",
            "rule ops of policy p, by acme, denies team ops",
        )
    ]


def test_neither_is_checked_where_a_node_below_is_held_even_by_a_refused_write() -> None:
    keep_ops = {"handle": "keep-ops", "match": {"kind": "team", "handle": "ops"}, "required": True}
    held = frozenset({NodePath()})  # the node the walk puts these objects in
    org = built_ok(organization(teams=[policy("p", team("devs"), TEAMS, keep_ops)]))
    assert check_subtree_bounds(org, held) == ()
    names_only = TEAMS | {"writable": ["github.name"]}
    refused = found(policy("p", team("devs", privacy="closed"), names_only, keep_ops))
    assert codes(refused) == [Code.POLICY_VIOLATION]  # the refused write, which holds acme
    assert "isn't writable" in refused[0][2]


def names(*globs: str) -> dict[str, Any]:
    return TEAMS | {"validate": [{"path": "github.name", "glob": list(globs)}]}


def test_a_glob_wider_than_an_ancestors_is_no_error_and_the_ancestors_glob_still_holds() -> None:
    wider = names("*")
    outer = names("platform-*", "platform")
    assert found(policy("outer", policy("inner", team("platform"), wider), outer, DELEGATION)) == []
    [(code, at, summary)] = found(
        policy("outer", policy("inner", team("ops"), wider), outer, DELEGATION)
    )
    assert (code, at) == (
        Code.POLICY_VIOLATION,
        "spec.teams[0].spec.child.spec.child.spec.github.name",
    )
    assert summary == "team ops's github.name fails rule teams of policy outer, by acme"


def privacy(**keywords: Any) -> dict[str, Any]:
    return TEAMS | {"validate": [{"path": "github.privacy", **keywords}]}


def test_a_check_looser_than_an_ancestors_is_no_warning_and_both_run() -> None:
    either = privacy(**{"in": ["closed", "secret"]})
    closed = privacy(const="closed")
    assert (
        found(
            policy(
                "outer", policy("inner", team("devs", privacy="closed"), either), closed, DELEGATION
            )
        )
        == []
    )
    [(code, _, summary)] = found(
        policy("outer", policy("inner", team("devs", privacy="secret"), either), closed, DELEGATION)
    )
    assert (code, summary) == (
        Code.POLICY_VIOLATION,
        "team devs's github.privacy fails rule teams of policy outer, by acme",
    )


def test_a_required_rule_is_met_only_by_a_match_its_when_holds_on() -> None:
    closed = [{"path": "github.privacy", "const": "closed"}]
    a_closed_team = {"handle": "a-closed-team", "match": {"kind": "team", "when": closed}}
    required = a_closed_team | {"required": True}
    assert found(policy("p", team("devs", privacy="closed"), TEAMS, required)) == []
    assert found(policy("p", team("devs", privacy="secret"), TEAMS, required)) == [
        (
            Code.POLICY_VIOLATION,
            "spec.teams[0].spec.child",
            "nothing below policy p, by acme, is what its rule a-closed-team requires",
        )
    ]
