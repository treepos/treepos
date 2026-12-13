"""What a policy's checks share: how a finding names an object, and a violation of a policy."""

from treepos.core.codes import Code
from treepos.core.paths import FieldPath, NodePath
from treepos.framework.built import Built
from treepos.framework.catalogue import Catalogue
from treepos.framework.kind import Kind, Role
from treepos.framework.placed import Placed
from treepos.framework.problem import Problem
from treepos.framework.spec import Spec
from treepos.kinds.policy.problems import named, violation

THING = Catalogue.build([Kind(name="thing", role=Role.OBJECT, spec=Spec)]).definition("thing")


def thing(handle: str | None) -> Built:
    return Built(Placed(THING, handle, None, Spec()), NodePath())


def test_an_object_is_named_by_its_kind_and_its_handle() -> None:
    assert named(thing("devs")) == "thing devs"


def test_one_with_no_handle_is_named_by_its_kind_alone() -> None:
    assert named(thing(None)) == "thing"


def test_a_violation_is_the_objects_unless_its_at_one_of_its_fields() -> None:
    at = FieldPath(("github", "visibility"))
    assert violation("no") == Problem(Code.POLICY_VIOLATION, {"problem": "no"}, FieldPath())
    assert violation("no", at) == Problem(Code.POLICY_VIOLATION, {"problem": "no"}, at)
