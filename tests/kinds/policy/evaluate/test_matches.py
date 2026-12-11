"""Whether a rule matches an object: by its kind, handle and depth, less what it excludes."""

from typing import Any

from tests.support.walk import built, written

from treepos.framework.built import Built
from treepos.kinds.policy.evaluate.matches import matches
from treepos.kinds.policy.evaluate.target import Target
from treepos.kinds.policy.rule import Rule


def team(handle: str = "devs") -> Target:
    tree, _ = built(written("team", handle, github={"name": handle}))
    assert isinstance(tree, Built)
    return Target(tree, 0)


def rule(**fields: Any) -> Rule:
    return Rule.model_validate({"handle": "r", "match": {"kind": "team"}} | fields)


def test_a_rule_matches_by_kind_handle_and_depth_less_its_exclude() -> None:
    devs = team()
    assert matches(rule(), devs)
    assert matches(rule(match={"kind": "*", "handle": "d*", "depth": 0}), devs)
    assert not matches(rule(match={"kind": "repository"}), devs)
    assert not matches(rule(match={"kind": "team", "handle": "ops"}), devs)
    assert not matches(rule(match={"kind": "team", "key": "main"}), devs)
    assert not matches(rule(exclude={"handle": "devs"}), devs)
    assert matches(rule(exclude={}), devs)  # an exclude that names nothing takes nothing out
    assert not matches(rule(match={"kind": "team", "depth": 0}), Target(devs.built, 1))
