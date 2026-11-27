"""A policy chain's verdict on what's below it: writable fields, the values that end up, and checks.

Each case wraps the org's teams in policies and runs every pass-through's bounds on the tree.
"""

from typing import Any

from tests.support.walk import built, written

from treepos.core.codes import Code
from treepos.phases.compile.bounds import check_bounds

TEAMS = {"handle": "teams", "match": {"kind": "team"}}


def policy(handle: str, child: dict[str, Any], *rules: dict[str, Any]) -> dict[str, Any]:
    return written("policy", handle, rules=list(rules), child=child)


def team(name: str, **github: Any) -> dict[str, Any]:
    return written("team", name.lower(), github={"name": name} | github)


def verdict(*teams: dict[str, Any]) -> list[tuple[str, str]]:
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
    found = check_bounds(org)
    assert all(f.code is Code.POLICY_VIOLATION for f in found)
    return [(str(f.at), f.summary) for f in found]


def test_with_no_rules_nothing_below_may_be_written() -> None:
    assert verdict(policy("p", team("devs"))) == [
        (
            "spec.teams[0].spec.child.spec.github.name",
            "team devs's github.name isn't writable here: policy p doesn't allow it",
        )
    ]


def test_a_rule_makes_its_kinds_fields_writable_and_its_checks_run_on_the_values() -> None:
    names = TEAMS | {
        "writable": ["*"],
        "validate": [{"path": "github.name", "glob": ["platform-*"]}],
    }
    assert verdict(policy("p", team("platform-devs"), names)) == []
    assert verdict(policy("p", team("devs"), names)) == [
        (
            "spec.teams[0].spec.child.spec.github.name",
            "team devs's github.name fails rule teams of policy p, by acme",
        )
    ]


def test_a_field_taken_out_isnt_writable_and_its_default_is_checked_instead() -> None:
    rule = TEAMS | {
        "writable": ["*", "!github.privacy"],
        "validate": [{"path": "github.privacy", "in": ["closed"]}],
    }
    assert verdict(policy("p", team("devs", privacy="closed"), rule)) == [
        (
            "spec.teams[0].spec.child.spec.github.privacy",
            "team devs's github.privacy isn't writable here: policy p doesn't allow it",
        ),
        (
            "spec.teams[0].spec.child.spec.github.privacy",
            "team devs's github.privacy fails rule teams of policy p, by acme",
        ),
    ]


def test_every_policy_above_applies_at_once_and_the_nearest_refusing_is_named() -> None:
    outer = TEAMS | {"writable": ["*"]}
    inner = TEAMS | {"writable": ["github.name"]}
    delegation = {"handle": "delegation", "match": {"kind": "policy"}, "writable": ["*"]}
    wrapped = policy(
        "outer", policy("inner", team("devs", privacy="closed"), inner), outer, delegation
    )
    assert verdict(wrapped) == [
        (
            "spec.teams[0].spec.child.spec.child.spec.github.privacy",
            "team devs's github.privacy isn't writable here: policy inner doesn't allow it",
        )
    ]


def test_a_grant_an_ancestor_doesnt_allow_is_the_lower_policys_error_naming_the_ancestor() -> None:
    outer = TEAMS | {"writable": ["github.name"]}
    delegation = {"handle": "delegation", "match": {"kind": "policy"}, "writable": ["*"]}
    inner = TEAMS | {"writable": ["github.privacy"]}
    found = verdict(policy("outer", policy("inner", team("devs"), inner), outer, delegation))
    assert (
        "spec.teams[0].spec.child.spec.rules",
        "rule teams makes github.privacy writable on team, which policy outer doesn't allow",
    ) in found


def test_a_policy_below_another_is_written_only_where_a_rule_makes_policies_writable() -> None:
    outer = TEAMS | {"writable": ["*"]}
    found = verdict(
        policy("outer", policy("inner", team("devs"), TEAMS | {"writable": ["*"]}), outer)
    )
    assert (
        "spec.teams[0].spec.child.spec.rules",
        "policy inner's rules isn't writable here: policy outer doesn't allow it",
    ) in found


def test_a_rule_that_denies_its_kind_fails_every_match() -> None:
    deny = TEAMS | {"deny": True}
    assert (
        "spec.teams[0].spec.child",
        "rule teams of policy p, by acme, denies team devs",
    ) in verdict(policy("p", team("devs"), deny))


def test_a_rules_handle_and_exclude_choose_what_it_applies_to() -> None:
    only_ops = {
        "handle": "ops",
        "match": {"kind": "team", "handle": "o*"},
        "writable": ["*"],
        "validate": [{"path": "github.privacy", "const": "secret"}],
    }
    assert verdict(policy("p", team("devs"), only_ops, TEAMS | {"writable": ["*"]})) == []
    excluded = only_ops | {"exclude": {"handle": "ops"}}
    assert (
        verdict(policy("p", team("ops", privacy="closed"), excluded, TEAMS | {"writable": ["*"]}))
        == []
    )


def test_a_grant_of_what_an_ancestor_takes_out_is_the_lower_policys_error_too() -> None:
    outer = TEAMS | {"writable": ["*", "!github.privacy"]}
    delegation = {"handle": "delegation", "match": {"kind": "policy"}, "writable": ["*"]}
    for granted in ("github.privacy", "github"):
        inner = TEAMS | {"writable": [granted]}
        found = verdict(policy("outer", policy("inner", team("devs"), inner), outer, delegation))
        assert (
            "spec.teams[0].spec.child.spec.rules",
            f"rule teams makes {granted} writable on team, which policy outer doesn't allow",
        ) in found
