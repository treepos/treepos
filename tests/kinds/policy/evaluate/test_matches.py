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
    return Target(tree.placed, 0)


def rule(**fields: Any) -> Rule:
    return Rule.model_validate({"handle": "r", "match": {"kind": "team"}} | fields)


def test_a_rule_matches_by_kind_handle_and_depth_less_its_exclude() -> None:
    devs = team()
    assert matches(rule(), devs)
    assert matches(rule(match={"kind": "*", "handle": "d*", "depth": 0}), devs)
    assert not matches(rule(match={"kind": "repository"}), devs)
    assert not matches(rule(match={"kind": "team", "handle": "ops"}), devs)
    assert not matches(rule(exclude={"handle": "devs"}), devs)
    assert matches(rule(exclude={}), devs)  # an exclude that names nothing takes nothing out
    assert not matches(rule(match={"kind": "team", "depth": 0}), Target(devs.placed, 1))


def closed(handle: str = "devs", **fields: Any) -> Target:
    tree, _ = built(written("team", handle, github={"name": handle, "privacy": "closed"}, **fields))
    assert isinstance(tree, Built)
    return Target(tree.placed, 0)


CLOSED = {"path": "github.privacy", "const": "closed"}
SECRET = {"path": "github.privacy", "const": "secret"}


def test_a_rule_matches_only_where_every_condition_of_its_when_holds() -> None:
    devs = closed()
    assert matches(rule(match={"kind": "team", "when": [CLOSED]}), devs)
    assert not matches(rule(match={"kind": "team", "when": [CLOSED, SECRET]}), devs)
    assert not matches(rule(match={"kind": "team", "when": [SECRET]}), devs)


def test_a_condition_reads_a_kinds_default_and_a_path_the_kind_lacks_holds_nothing() -> None:
    config, _ = built(written("repository_config", "api"))
    assert isinstance(config, Built)
    private = {"path": "github.visibility", "const": "private"}  # the kind's default
    assert matches(rule(match={"kind": "*", "when": [private]}), Target(config.placed, 0))
    assert not matches(rule(match={"kind": "*", "when": [private]}), team())


def test_a_when_of_an_exclude_takes_out_what_it_holds_on_alone_or_with_other_fields() -> None:
    devs = closed()
    assert not matches(rule(exclude={"when": [CLOSED]}), devs)
    assert matches(rule(exclude={"when": [SECRET]}), devs)
    assert matches(rule(exclude={"handle": "ops", "when": [CLOSED]}), devs)


def test_a_condition_on_a_list_reads_every_element_with_brackets_and_one_with_includes() -> None:
    renamed = closed(previously=["Devs Old", "Developers"])
    each = {"path": "previously[]", "glob": ["D*"]}
    assert matches(rule(match={"kind": "team", "when": [each]}), renamed)
    assert matches(rule(match={"kind": "team", "when": [each]}), team())  # holds on an empty list
    named = {"path": "previously", "includes": ["Developers"]}
    assert matches(rule(match={"kind": "team", "when": [named]}), renamed)
    assert not matches(rule(match={"kind": "team", "when": [named]}), team())
