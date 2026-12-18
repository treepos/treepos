"""`policy`: its rules, and the child it passes through, as research's example writes them."""

from typing import Any

import pytest
from pydantic import ValidationError

from treepos.kinds.policy.spec import PolicySpec

CHILD: dict[str, Any] = {"kind": "ref/file", "spec": {"file": "data.yaml"}}


def policy(*rules: dict[str, Any]) -> PolicySpec:
    return PolicySpec.model_validate({"rules": list(rules), "child": CHILD})


def test_research_example_reads_as_written() -> None:
    spec = policy(
        {
            "handle": "repositories",
            "match": {"kind": "repository", "handle": "*", "depth": 1},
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
            ],
            "distinct": {"path": "github.access.collaborators[].id", "max": 3},
        },
        {
            "handle": "no-internal-wiki",
            "match": {
                "kind": "repository_config",
                "when": [{"path": "github.visibility", "const": "internal"}],
            },
            "exclude": {"when": [{"path": "github.topics", "includes": ["docs"]}]},
            "validate": [{"path": "github.has_wiki", "const": False}],
        },
        {"handle": "keep-api", "match": {"kind": "repository", "handle": "api"}, "required": True},
        {"handle": "no-other-repos", "match": {"kind": "ref/repo", "depth": 1}, "deny": True},
    )
    repositories, configs, collaborators, wiki, keep, deny = spec.rules
    assert (repositories.match.kind, repositories.match.depth) == (("repository",), 1)
    assert configs.writable == ("*", "!github.allow_forking")
    assert configs.validate_[0].in_ == ("private", "internal")
    assert collaborators.distinct is not None
    assert wiki.match.when[0].const == "internal"
    assert wiki.exclude is not None
    assert wiki.exclude.when[0].includes == ("docs",)
    assert (keep.required, deny.deny) == (True, True)


def test_a_policy_with_no_rules_passes_its_child_through_letting_nothing_be_written() -> None:
    assert policy().rules == ()


def test_a_rules_handle_is_unique_in_its_policy() -> None:
    rule = {"handle": "teams", "match": {"kind": "team"}}
    with pytest.raises(ValidationError, match="'teams' is written twice"):
        policy(rule, rule | {"match": {"kind": "repository"}})


def test_a_policy_passes_a_child_through_so_it_must_have_one() -> None:
    with pytest.raises(ValidationError, match="child"):
        PolicySpec.model_validate({"rules": []})
