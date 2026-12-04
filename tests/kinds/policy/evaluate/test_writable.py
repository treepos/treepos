"""What one policy makes writable on an object, and whether a rule matches it."""

from typing import Any

from tests.support.walk import built, written

from treepos.framework.built import Built
from treepos.kinds.policy.evaluate.matches import matches
from treepos.kinds.policy.evaluate.target import Target
from treepos.kinds.policy.evaluate.writable import writable
from treepos.kinds.policy.rule import Rule
from treepos.kinds.policy.spec_0_1 import PolicySpec0_1

CHILD: dict[str, Any] = {"kind": "team", "version": "0.1.0", "handle": "x", "spec": {}}


def team(handle: str = "devs") -> Target:
    tree, _ = built(written("team", handle, github={"name": handle}))
    assert isinstance(tree, Built)
    return Target(tree, 0)


def policy(*rules: dict[str, Any]) -> PolicySpec0_1:
    return PolicySpec0_1.model_validate({"rules": list(rules), "child": CHILD})


def rule(**fields: Any) -> Rule:
    return Rule.model_validate({"handle": "r", "match": {"kind": "team"}} | fields)


def test_a_rule_matches_by_kind_handle_version_and_depth_less_its_exclude() -> None:
    devs = team()
    assert matches(rule(), devs)
    assert matches(rule(match={"kind": "*", "handle": "d*", "version": "0.*", "depth": 0}), devs)
    assert not matches(rule(match={"kind": "repository"}), devs)
    assert not matches(rule(match={"kind": "team", "handle": "ops"}), devs)
    assert not matches(rule(match={"kind": "team", "key": "main"}), devs)
    assert not matches(rule(exclude={"handle": "devs"}), devs)
    assert matches(rule(exclude={}), devs)  # an exclude that names nothing takes nothing out
    assert not matches(rule(match={"kind": "team", "depth": 0}), Target(devs.built, 1))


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
