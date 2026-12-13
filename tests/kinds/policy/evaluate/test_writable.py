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


def test_every_matching_rules_grants_less_every_taken_out_on_the_kind() -> None:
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
    assert not writable(out, devs, ("github", "privacy"))  # `!` holds on the kind, whatever else
    assert not writable(policy(), devs, ("github", "name"))


def test_a_path_taken_out_wins_over_one_another_entry_names() -> None:
    devs = team()
    named = {"handle": "a", "match": {"kind": "team"}, "writable": ["github.name"]}
    taken = {"handle": "b", "match": {"kind": "*"}, "writable": ["!github"]}
    assert writable(policy(named), devs, ("github", "name"))
    assert not writable(policy(named, taken), devs, ("github", "name"))
    own = {"handle": "a", "match": {"kind": "team"}, "writable": ["github.name", "!github"]}
    assert not writable(policy(own), devs, ("github", "name"))
