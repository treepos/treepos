"""What of a ruleset is compared: only the parameters treepos writes, a pull request rule with no
merge methods allowing all three, status checks as a set; and never one with bypass actors or not
enforced."""

from dataclasses import replace

from treepos.core.json import JSON
from treepos.github.ruleset.compare import same
from treepos.github.ruleset.model import Ruleset

PULL: dict[str, JSON] = {
    "required_approving_review_count": 1,
    "dismiss_stale_reviews_on_push": False,
    "require_last_push_approval": False,
    "required_review_thread_resolution": False,
    "require_code_owner_review": False,
    "allowed_merge_methods": ["merge", "squash", "rebase"],
}
CHECKS_LISTED: list[JSON] = [{"context": "ci"}, {"context": "lint", "integration_id": 5}]
CHECKS: dict[str, JSON] = {
    "strict_required_status_checks_policy": True,
    "do_not_enforce_on_create": False,
    "required_status_checks": CHECKS_LISTED,
}
DESIRED = Ruleset(
    "api",
    "treepos branch: main",
    ("refs/heads/main",),
    {"pull_request": PULL, "required_status_checks": CHECKS, "deletion": {}},
)


def test_one_as_declared_is_the_same() -> None:
    assert same(DESIRED, replace(DESIRED, id=7))


def test_a_parameter_treepos_never_sends_isnt_compared() -> None:
    rules = {**DESIRED.rules, "pull_request": {**PULL, "required_reviewers": [{"x": 1}]}}
    assert same(DESIRED, replace(DESIRED, rules=rules))


def test_a_pull_request_rule_with_no_merge_methods_allows_all_three() -> None:
    pull = {k: v for k, v in PULL.items() if k != "allowed_merge_methods"}
    assert same(DESIRED, replace(DESIRED, rules={**DESIRED.rules, "pull_request": pull}))


def test_merge_methods_and_status_checks_are_compared_as_sets() -> None:
    pull = {**PULL, "allowed_merge_methods": ["rebase", "merge", "squash"]}
    checks = {**CHECKS, "required_status_checks": list(reversed(CHECKS_LISTED))}
    rules = {**DESIRED.rules, "pull_request": pull, "required_status_checks": checks}
    assert same(DESIRED, replace(DESIRED, rules=rules))


def test_a_parameter_treepos_writes_otherwise_isnt_the_same() -> None:
    pull = {**PULL, "required_approving_review_count": 2}
    assert not same(DESIRED, replace(DESIRED, rules={**DESIRED.rules, "pull_request": pull}))


def test_a_rule_more_or_fewer_isnt_the_same() -> None:
    assert not same(DESIRED, replace(DESIRED, rules={**DESIRED.rules, "non_fast_forward": {}}))
    assert not same(DESIRED, replace(DESIRED, rules={"deletion": {}}))


def test_other_refs_arent_the_same() -> None:
    assert not same(DESIRED, replace(DESIRED, include=("refs/heads/dev",)))


def test_one_leaving_refs_out_isnt_the_same() -> None:
    assert not same(DESIRED, replace(DESIRED, exclude=("refs/heads/main",)))


def test_one_with_bypass_actors_or_not_enforced_isnt_the_same() -> None:
    assert not same(DESIRED, replace(DESIRED, bypass=({"actor_id": 1},)))
    assert not same(DESIRED, replace(DESIRED, enforcement="evaluate"))
