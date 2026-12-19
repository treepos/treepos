"""Whether a rule matches an object: by its kind, handle and depth, less what it excludes."""

from typing import Any, Literal

from tests.support.walk import built, written

from treepos.framework.built import Built
from treepos.framework.catalogue import Catalogue
from treepos.framework.kind import Kind, Role
from treepos.framework.many import Many
from treepos.framework.spec import Spec
from treepos.kinds.policy.evaluate.matches import matches
from treepos.kinds.policy.evaluate.target import Target
from treepos.kinds.policy.rule import Rule


class LampGitHub(Spec):
    name: str
    finish: Literal["matte", "gloss"] | None = None


class Lamp(Spec):
    github: LampGitHub
    previously: Many[str] = ()


class ShadeGitHub(Spec):
    color: str = "white"


class Shade(Spec):
    github: ShadeGitHub = ShadeGitHub()


CATALOGUE = Catalogue.build(
    [
        Kind(name="lamp", role=Role.OBJECT, spec=Lamp),
        Kind(name="shade", role=Role.OBJECT, spec=Shade),
    ]
)


def target(document: dict[str, Any]) -> Target:
    tree, _ = built(document, CATALOGUE)
    assert isinstance(tree, Built)
    return Target(tree.placed, 0)


def lamp(handle: str = "devs") -> Target:
    return target(written("lamp", handle, github={"name": handle}))


def rule(**fields: Any) -> Rule:
    return Rule.model_validate({"handle": "r", "match": {"kind": "lamp"}} | fields)


def test_a_rule_matches_by_kind_handle_and_depth_less_its_exclude() -> None:
    devs = lamp()
    assert matches(rule(), devs)
    assert matches(rule(match={"kind": "*", "handle": "d*", "depth": 0}), devs)
    assert not matches(rule(match={"kind": "shade"}), devs)
    assert not matches(rule(match={"kind": "lamp", "handle": "ops"}), devs)
    assert not matches(rule(exclude={"handle": "devs"}), devs)
    assert matches(rule(exclude={}), devs)  # an exclude that names nothing takes nothing out
    assert not matches(rule(match={"kind": "lamp", "depth": 0}), Target(devs.placed, 1))


def matte(handle: str = "devs", **fields: Any) -> Target:
    return target(written("lamp", handle, github={"name": handle, "finish": "matte"}, **fields))


MATTE = {"path": "github.finish", "const": "matte"}
GLOSS = {"path": "github.finish", "const": "gloss"}


def test_a_rule_matches_only_where_every_condition_of_its_when_holds() -> None:
    devs = matte()
    assert matches(rule(match={"kind": "lamp", "when": [MATTE]}), devs)
    assert not matches(rule(match={"kind": "lamp", "when": [MATTE, GLOSS]}), devs)
    assert not matches(rule(match={"kind": "lamp", "when": [GLOSS]}), devs)


def test_a_condition_reads_a_kinds_default_and_a_path_the_kind_lacks_holds_nothing() -> None:
    shade = target(written("shade", "desk"))
    white = {"path": "github.color", "const": "white"}  # the kind's default
    assert matches(rule(match={"kind": "*", "when": [white]}), shade)
    assert not matches(rule(match={"kind": "*", "when": [white]}), lamp())


def test_a_when_of_an_exclude_takes_out_what_it_holds_on_alone_or_with_other_fields() -> None:
    devs = matte()
    assert not matches(rule(exclude={"when": [MATTE]}), devs)
    assert matches(rule(exclude={"when": [GLOSS]}), devs)
    assert matches(rule(exclude={"handle": "ops", "when": [MATTE]}), devs)


def test_a_condition_on_a_list_reads_every_element_with_brackets_and_one_with_includes() -> None:
    renamed = matte(previously=["Devs Old", "Developers"])
    each = {"path": "previously[]", "glob": ["D*"]}
    assert matches(rule(match={"kind": "lamp", "when": [each]}), renamed)
    assert matches(rule(match={"kind": "lamp", "when": [each]}), lamp())  # holds on an empty list
    named = {"path": "previously", "includes": ["Developers"]}
    assert matches(rule(match={"kind": "lamp", "when": [named]}), renamed)
    assert not matches(rule(match={"kind": "lamp", "when": [named]}), lamp())
