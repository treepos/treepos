"""A policy chain's verdict on what's below it: writable fields, the values that end up, and checks.

Each case wraps the org's teams in policies and runs every pass-through's bounds on the tree.
"""

from typing import Any

import pytest
from tests.support.org import organization
from tests.support.trees import DELEGATION, policy, team
from tests.support.walk import built_ok

from treepos.core.codes import Code
from treepos.phases.compile.bounds import check_bounds

TEAMS = {"handle": "teams", "match": {"kind": "team"}}
RULES = "spec.teams[0].spec.child.spec.rules"


def verdict(*teams: dict[str, Any]) -> list[tuple[str, str]]:
    found = check_bounds(built_ok(organization(teams=list(teams))))
    assert all(f.code is Code.POLICY_VIOLATION for f in found)
    return [(str(f.at), f.summary) for f in found]


def said(found: list[tuple[str, str]], at: str, *parts: str) -> bool:
    """Whether a finding at `at` has each of `parts` in its summary."""
    return any(where == at and all(part in summary for part in parts) for where, summary in found)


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
    found = verdict(policy("p", team("devs", privacy="closed"), rule))
    privacy = "spec.teams[0].spec.child.spec.github.privacy"
    assert [at for at, _ in found] == [privacy, privacy]
    assert "isn't writable here" in found[0][1]
    assert "fails rule teams" in found[1][1]


def test_every_policy_above_applies_at_once_and_the_nearest_refusing_is_named() -> None:
    outer = TEAMS | {"writable": ["*"]}
    inner = TEAMS | {"writable": ["github.name"]}
    wrapped = policy(
        "outer", policy("inner", team("devs", privacy="closed"), inner), outer, DELEGATION
    )
    [(at, summary)] = verdict(wrapped)
    assert at == "spec.teams[0].spec.child.spec.child.spec.github.privacy"
    assert "policy inner doesn't allow it" in summary


def test_a_policy_below_another_is_written_only_where_a_rule_makes_policies_writable() -> None:
    outer = TEAMS | {"writable": ["*"]}
    found = verdict(
        policy("outer", policy("inner", team("devs"), TEAMS | {"writable": ["*"]}), outer)
    )
    assert said(found, RULES, "policy inner's rules isn't writable", "policy outer")


def test_a_rule_that_denies_its_kind_fails_every_match() -> None:
    deny = TEAMS | {"deny": True}
    assert (
        "spec.teams[0].spec.child",
        "rule teams of policy p, by acme, denies team devs",
    ) in verdict(policy("p", team("devs"), deny))


def test_a_rule_that_denies_its_kind_and_checks_it_fails_every_match_and_each_check() -> None:
    checked = TEAMS | {"deny": True, "validate": [{"path": "github.privacy", "const": "secret"}]}
    found = verdict(policy("p", team("devs", privacy="closed"), checked | {"writable": ["*"]}))
    assert found == [
        ("spec.teams[0].spec.child", "rule teams of policy p, by acme, denies team devs"),
        (
            "spec.teams[0].spec.child.spec.github.privacy",
            "team devs's github.privacy fails rule teams of policy p, by acme",
        ),
    ]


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


@pytest.mark.parametrize(
    "outer",
    [["github.name"], ["*", "!github.privacy"]],
    ids=["an ancestor not granting it", "an ancestor taking it out"],
)
@pytest.mark.parametrize("granted", ["github.privacy", "github"])
def test_a_grant_wider_than_an_ancestors_is_no_error_and_the_ancestor_still_refuses_the_write(
    outer: list[str], granted: str
) -> None:
    inner = TEAMS | {"writable": [granted]}
    below = policy("inner", team("devs", privacy="closed"), inner)
    found = verdict(policy("outer", below, TEAMS | {"writable": outer}, DELEGATION))
    assert (
        "spec.teams[0].spec.child.spec.child.spec.github.privacy",
        "team devs's github.privacy isn't writable here: policy outer doesn't allow it",
    ) in found
    assert not any(at.startswith(RULES) for at, _ in found)
