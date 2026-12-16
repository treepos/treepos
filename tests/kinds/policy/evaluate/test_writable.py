"""What one policy makes writable on an object."""

from typing import Any

from tests.support.walk import built, written

from treepos.framework.built import Built
from treepos.kinds.policy.evaluate.target import Target
from treepos.kinds.policy.evaluate.writable import writable
from treepos.kinds.policy.spec import PolicySpec

CHILD: dict[str, Any] = {"kind": "team", "handle": "x", "spec": {}}


def team(handle: str = "devs") -> Target:
    tree, _ = built(written("team", handle, github={"name": handle}))
    assert isinstance(tree, Built)
    return Target(tree.placed, 0)


def policy(*rules: dict[str, Any]) -> PolicySpec:
    return PolicySpec.model_validate({"rules": list(rules), "child": CHILD})


def test_every_matching_rules_grants_less_what_each_matching_rule_takes_out() -> None:
    devs = team()
    granting = policy({"handle": "a", "match": {"kind": "team"}, "writable": ["github.*"]})
    assert writable(granting, devs, ("github", "name"))
    assert not writable(granting, devs, ("github",))
    out = policy(
        {"handle": "a", "match": {"kind": "team"}, "writable": ["*"]},
        {
            "handle": "b",
            "match": {"kind": "team", "handle": "ops"},
            "writable": ["!github.privacy"],
        },
    )
    assert writable(out, devs, ("github", "name"))
    assert writable(out, devs, ("github", "privacy"))  # ops's `!` doesn't reach devs
    assert not writable(out, team("ops"), ("github", "privacy"))  # whatever rule a grants
    assert not writable(policy(), devs, ("github", "name"))


def test_a_star_taken_out_leaves_nothing_writable_on_what_its_rule_matches() -> None:
    closed = policy(
        {"handle": "a", "match": {"kind": "team"}, "writable": ["*"]},
        {
            "handle": "b",
            "match": {"kind": "team"},
            "exclude": {"handle": "ops"},
            "writable": ["!*"],
        },
    )
    assert not writable(closed, team(), ("github", "name"))
    assert writable(closed, team("ops"), ("github", "name"))


def test_each_element_of_a_list_is_covered_by_its_path_with_brackets() -> None:
    elements = policy({"handle": "a", "match": {"kind": "team"}, "writable": ["previously[]"]})
    assert writable(elements, team(), ("previously", 0))
    assert not writable(elements, team(), ("previously",))  # written empty, it's the list


def test_a_path_taken_out_wins_over_one_another_entry_names() -> None:
    devs = team()
    named = {"handle": "a", "match": {"kind": "team"}, "writable": ["github.name"]}
    taken = {"handle": "b", "match": {"kind": "*"}, "writable": ["!github"]}
    assert writable(policy(named), devs, ("github", "name"))
    assert not writable(policy(named, taken), devs, ("github", "name"))
    own = {"handle": "a", "match": {"kind": "team"}, "writable": ["github.name", "!github"]}
    assert not writable(policy(own), devs, ("github", "name"))
