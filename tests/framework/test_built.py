"""The built tree: finding an object held inside another."""

from treepos.core.paths import FieldPath, NodePath
from treepos.core.versions import SemVer
from treepos.framework.built import Built, Child
from treepos.framework.catalogue import Catalogue
from treepos.framework.kind import Kind, Role, Version
from treepos.framework.placed import Placed
from treepos.framework.spec import Spec

VERSION = SemVer.parse("0.1.0")
THING = Catalogue.build(
    [Kind(name="thing", role=Role.ENTRY, model=Spec, versions=(Version(line="0.1", spec=Spec),))]
).definition("thing", VERSION)


def thing(*children: Child) -> Built:
    return Built(Placed(THING, VERSION, None, None, Spec()), NodePath(), children)


def test_a_held_object_is_found_by_the_field_that_holds_it() -> None:
    inner = thing()
    holder = thing(Child(FieldPath(("at",)), inner))
    assert holder.child(FieldPath(("at",))) is inner


def test_a_field_holding_nothing_built_finds_nothing() -> None:
    assert thing().child(FieldPath(("at",))) is None
