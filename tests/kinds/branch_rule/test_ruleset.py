"""A branch rule as its ruleset: named after its name, covering its patterns but those it leaves
out, with a rule for each requirement by GitHub's names, nothing checked of what's written."""

from treepos.github.ruleset.model import Ruleset
from treepos.kinds.branch_rule.ruleset import as_ruleset
from treepos.kinds.branch_rule.spec import BranchRuleSpec


def rule(**github: object) -> BranchRuleSpec:
    return BranchRuleSpec.model_validate(
        {"github": {"name": "main", "patterns": ["main"], **github}}
    )


def test_a_rule_requiring_nothing_stops_force_pushes_and_deletion() -> None:
    assert as_ruleset(rule(), "api", public=True) == Ruleset(
        "api",
        "treepos branch: main",
        ("refs/heads/main",),
        {"non_fast_forward": {}, "deletion": {}},
    )


def test_a_rule_allowing_force_pushes_and_deletion_requiring_nothing_has_no_rules() -> None:
    assert (
        as_ruleset(rule(allow_force_push=True, allow_deletion=True), "api", public=True).rules == {}
    )


def test_githubs_own_patterns_are_passed_through_and_the_rest_are_branches() -> None:
    made = as_ruleset(
        rule(name="releases", patterns=["~DEFAULT_BRANCH", "release/*"], exclude=["release/old"]),
        "api",
        public=True,
    )
    assert made.name == "treepos branch: releases"
    assert made.include == ("~DEFAULT_BRANCH", "refs/heads/release/*")
    assert made.exclude == ("refs/heads/release/old",)


def test_each_requirement_is_its_rule() -> None:
    made = as_ruleset(
        rule(
            pull_request={"approvals": 2, "merge_methods": ["squash"]},
            status_checks={
                "strict": True,
                "checks": [{"context": "ci"}, {"context": "x", "app_id": 5}],
            },
            signed_commits=True,
            linear_history=True,
        ),
        "api",
        public=False,
    )
    assert set(made.rules) == {
        "pull_request",
        "required_status_checks",
        "required_signatures",
        "required_linear_history",
        "non_fast_forward",
        "deletion",
    }
    assert made.rules["pull_request"]["required_approving_review_count"] == 2
    assert made.rules["pull_request"]["allowed_merge_methods"] == ["squash"]
    assert made.rules["required_status_checks"]["required_status_checks"] == [
        {"context": "ci"},
        {"context": "x", "integration_id": 5},
    ]
    assert made.public is False
