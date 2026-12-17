"""What of a ruleset is compared: only the rule parameters treepos writes, a pull request rule with
no merge methods allowing all three, status checks, refs and bypass actors as sets, a bypass actor
by its ID, type and mode; and its target and enforcement as declared."""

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


ADMIN: JSON = {"actor_id": 1, "actor_type": "OrganizationAdmin", "bypass_mode": "always"}
TEAM: JSON = {"actor_id": 5, "actor_type": "Team", "bypass_mode": "pull_request"}
DECLARED = replace(
    DESIRED,
    bypass=(ADMIN, TEAM),
    enforcement="disabled",
    exclude=("refs/heads/a", "refs/heads/b"),
)


def test_what_a_rule_declares_beyond_the_defaults_is_the_same_live() -> None:
    assert same(DECLARED, replace(DECLARED, id=7))


def test_refs_left_out_and_bypass_actors_are_compared_in_any_order() -> None:
    live = replace(DECLARED, bypass=(TEAM, ADMIN), exclude=("refs/heads/b", "refs/heads/a"))
    assert same(DECLARED, live)


def test_a_bypass_actor_is_compared_by_its_id_type_and_mode_alone() -> None:
    shown: JSON = {
        "actor_id": 1,
        "actor_type": "OrganizationAdmin",
        "bypass_mode": "always",
        "x": 1,
    }
    assert same(replace(DESIRED, bypass=(ADMIN,)), replace(DESIRED, bypass=(shown,)))
    assert not same(replace(DESIRED, bypass=(ADMIN,)), replace(DESIRED, bypass=(TEAM,)))


def test_a_bypass_actor_naming_no_mode_is_githubs_always() -> None:
    unnamed: JSON = {"actor_id": 1, "actor_type": "OrganizationAdmin"}
    null: JSON = {"actor_id": 1, "actor_type": "OrganizationAdmin", "bypass_mode": None}
    assert same(replace(DESIRED, bypass=(unnamed,)), replace(DESIRED, bypass=(ADMIN,)))
    assert same(replace(DESIRED, bypass=(null,)), replace(DESIRED, bypass=(ADMIN,)))


def test_bypass_actors_holding_mappings_or_no_mapping_are_compared_in_any_order() -> None:
    one: JSON = {"actor_id": {"a": 1, "b": 2}, "actor_type": "Team"}
    other: JSON = {"actor_id": {"a": 1, "c": 0}, "actor_type": "Team"}
    reordered: JSON = {"actor_id": {"b": 2, "a": 1}, "actor_type": "Team"}
    desired = replace(DESIRED, bypass=(one, other, "odd"))
    assert same(desired, replace(DESIRED, bypass=("odd", other, reordered)))


def test_another_target_isnt_the_same() -> None:
    assert not same(DESIRED, replace(DESIRED, target="tag"))


def test_a_bypass_actor_github_gives_back_with_no_id_matches_by_its_type_and_mode() -> None:
    read: JSON = {"actor_id": None, "actor_type": "OrganizationAdmin", "bypass_mode": "always"}
    assert same(replace(DESIRED, bypass=(ADMIN,)), replace(DESIRED, bypass=(read,)))
    assert not same(replace(DESIRED, bypass=(TEAM,)), replace(DESIRED, bypass=(read,)))
    two: JSON = {"actor_id": 2, "actor_type": "OrganizationAdmin", "bypass_mode": "always"}
    live = replace(DESIRED, bypass=(read, ADMIN))
    assert same(replace(DESIRED, bypass=(two, ADMIN)), live)  # the exact match is taken first
