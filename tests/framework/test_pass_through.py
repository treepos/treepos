"""A pass-through: what it passes through, and which of those above a place are of a kind, each
with how far below its child the place is."""

from treepos.core.paths import NodePath
from treepos.framework.built import Built
from treepos.framework.catalogue import Catalogue
from treepos.framework.holds import Held
from treepos.framework.kind import Kind, Role
from treepos.framework.pass_through import Wrapping, child_of, wrappings
from treepos.framework.placed import Placed
from treepos.framework.spec import Spec


class Wrap(Spec):
    child: Held


WRAP = Kind(name="wrap", role=Role.PASS_THROUGH, spec=Wrap)
FENCE = Kind(name="fence", role=Role.PASS_THROUGH, spec=Wrap)
CATALOGUE = Catalogue.build([WRAP, FENCE])


def placed(kind: Kind[Wrap], handle: str) -> Placed[Wrap]:
    return Placed(CATALOGUE.definition(kind.name), handle, None, Wrap(child={"kind": "thing"}))


def around(kind: Kind[Wrap], handle: str) -> Built:
    return Built(placed(kind, handle), NodePath())


def test_a_pass_through_passes_through_its_child_as_written() -> None:
    assert child_of(placed(WRAP, "outer")) == {"kind": "thing"}


def test_only_those_of_the_kind_are_kept_outermost_first_each_with_its_depth() -> None:
    outer, fence, inner = around(WRAP, "outer"), around(FENCE, "fence"), around(WRAP, "inner")
    above = ((outer, 1), (fence, 2), (inner, 2))
    assert wrappings(above, WRAP, 3) == (Wrapping(outer, 2), Wrapping(inner, 1))


def test_an_object_in_the_pass_throughs_own_file_is_its_childs_at_depth_0() -> None:
    wrap = around(WRAP, "outer")
    assert wrappings(((wrap, 2),), WRAP, 2) == (Wrapping(wrap, 0),)
    assert wrappings(((wrap, 2),), WRAP, 1) == (Wrapping(wrap, 0),)
