"""`policy` 0.1: its rules, and the child it passes through, as research's example writes them."""

from typing import Any

import pytest
from pydantic import ValidationError

from treepos.kinds.policy.spec_0_1 import PolicySpec0_1

CHILD: dict[str, Any] = {"kind": "ref/file", "version": "0.1.0", "spec": {"file": "data.yaml"}}


def policy(*rules: dict[str, Any]) -> PolicySpec0_1:
    return PolicySpec0_1.model_validate({"rules": list(rules), "child": CHILD})


def test_research_example_reads_as_written() -> None:
    spec = policy(
        {
            "handle": "repositories",
            "match": {"kind": "repository", "handle": "*", "version": "0.1.*", "depth": 1},
            "exclude": {"handle": "platform-data-legacy"},
            "writable": ["*"],
            "validate": [{"path": "github.name", "glob": ["platform-data", "platform-data-*"]}],
        },
        {
            "handle": "configs",
            "match": {"kind": "repository_config"},
            "writable": ["*", "!github.allow_forking"],
            "validate": [
                {"path": "github.visibility", "in": ["private", "internal"]},
                {"path": "github.branches", "includes": ["main"]},
            ],
        },
        {
            "handle": "collaborators",
            "match": {"kind": "repository_config"},
            "validate": [
                {"path": "github.access.collaborators[].role", "in": ["read", "triage"]},
                {
                    "path": "github.has_wiki",
                    "const": False,
                    "when": [{"path": "github.visibility", "const": "internal"}],
                },
            ],
            "distinct": {"path": "github.access.collaborators[].id", "max": 3},
        },
        {"handle": "keep-api", "match": {"kind": "repository", "handle": "api"}, "required": True},
        {"handle": "no-other-repos", "match": {"kind": "ref/repo", "depth": 1}, "deny": True},
    )
    repositories, configs, collaborators, keep, deny = spec.rules
    assert (repositories.match.kind, repositories.match.depth) == (("repository",), 1)
    assert configs.writable == ("*", "!github.allow_forking")
    assert configs.validate_[0].in_ == ("private", "internal")
    assert collaborators.validate_[1].when[0].const == "internal"
    assert collaborators.distinct is not None
    assert (keep.required, deny.deny) == (True, True)


def test_a_policy_with_no_rules_passes_its_child_through_letting_nothing_be_written() -> None:
    assert policy().rules == ()


def test_a_rules_handle_is_unique_in_its_policy() -> None:
    rule = {"handle": "teams", "match": {"kind": "team"}}
    with pytest.raises(ValidationError, match="written twice"):
        policy(rule, rule)


def test_a_policy_passes_a_child_through_so_it_must_have_one() -> None:
    with pytest.raises(ValidationError, match="child"):
        PolicySpec0_1.model_validate({"rules": []})
