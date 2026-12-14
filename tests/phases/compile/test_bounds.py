"""Every pass-through's checks across its own subtree, asked at every level of the tree and turned
into findings where the object each is about was written."""

from collections.abc import Iterator, Mapping

from treepos.core.codes import Code
from treepos.core.files import Branch, FileAt
from treepos.core.findings import Finding
from treepos.core.paths import FieldPath, NodePath
from treepos.framework.built import Built, Child
from treepos.framework.catalogue import Catalogue
from treepos.framework.kind import Kind, Role
from treepos.framework.placed import Placed
from treepos.framework.problem import Problem
from treepos.framework.spec import Spec
from treepos.phases.compile.bounds import check_subtree_bounds

NAME = FieldPath(("spec", "name"))
CHILD = FieldPath(("spec", "child"))
ACME = NodePath(("acme",))


def _below(built: Built) -> Iterator[Built]:
    yield built
    for child in built.children:
        yield from _below(child.built)


def every_object(
    wrapper: Built, built: Built, held: frozenset[NodePath]
) -> Iterator[tuple[Built, Problem]]:
    """A check finding a problem in the name of each object it stands around, that one included,
    saying which it is, who found it and what was held."""
    for about in _below(built):
        params = {
            "by": str(wrapper.placed.handle),
            "about": str(about.placed.handle),
            "held": ",".join(sorted(str(node) for node in held)),
        }
        yield about, Problem(Code.POLICY_VIOLATION, params, NAME)


CATALOGUE = Catalogue.build(
    [
        Kind(name="thing", role=Role.OBJECT, spec=Spec),
        Kind(name="check", role=Role.PASS_THROUGH, spec=Spec, subtree_bounds=every_object),
        Kind(name="plain", role=Role.PASS_THROUGH, spec=Spec),  # no checks on its subtree
    ]
)
DEVS = FileAt("org-tree", Branch("main"), "teams/devs.yaml")
OPS = FileAt("ops-config", Branch("main"), "ops.yaml")


def placed(kind: str, handle: str) -> Placed[Spec]:
    return Placed(CATALOGUE.definition(kind), handle, None, Spec())


def check(*handles: str) -> tuple[Built, ...]:
    """Checks of these handles around an object, outermost first."""
    return tuple(Built(placed("check", handle), NodePath()) for handle in handles)


def thing(
    handle: str,
    *children: Child,
    file: FileAt = DEVS,
    file_node: NodePath = ACME,
    lines: Mapping[str, int] | None = None,
    wrapped_by: tuple[Built, ...] = (),
) -> Built:
    """A thing written at `spec.child` of `file`, an input of `file_node`."""
    return Built(
        placed("thing", handle),
        file_node.child(handle),
        children,
        at=CHILD,
        file_node=file_node,
        file=file,
        lines={"": 1, "/spec/child": 4} if lines is None else lines,
        wrapped_by=wrapped_by,
    )


def holding(handle: str, inner: Built, wrapped_by: tuple[Built, ...] = ()) -> Built:
    return thing(handle, Child(FieldPath(("spec", "teams", 0)), inner), wrapped_by=wrapped_by)


def said(findings: tuple[Finding, ...]) -> list[tuple[str, str]]:
    """Each finding as who found it and what it's about, in order."""
    return [(f.params["by"], f.params["about"]) for f in findings]


def test_a_problem_is_a_finding_where_the_object_it_is_about_was_written() -> None:
    ops_lines = {"": 1, "/spec/child": 2, "/spec/child/spec/name": 3}
    ops = thing("ops", file=OPS, file_node=NodePath(("acme", "devs")), lines=ops_lines)
    devs = holding("devs", ops, wrapped_by=check("p"))
    _, about_ops = check_subtree_bounds(devs, frozenset())
    assert about_ops.code is Code.POLICY_VIOLATION
    assert about_ops.params["about"] == "ops"
    assert about_ops.at == FieldPath(("spec", "child", "spec", "name"))  # its place, then the field
    assert (about_ops.node, about_ops.file, about_ops.line) == (NodePath(("acme", "devs")), OPS, 3)


def test_a_findings_line_is_the_one_its_file_gives_its_field() -> None:
    (finding,) = check_subtree_bounds(thing("devs", wrapped_by=check("p")), frozenset())
    assert finding.line == 4  # `spec.child`'s, as `spec.name` has none of its own


def test_each_pass_through_is_asked_outermost_first_at_every_level_of_the_tree() -> None:
    qa = thing("qa", wrapped_by=check("r"))
    ops = holding("ops", qa, wrapped_by=check("q"))
    devs = holding("devs", ops, wrapped_by=check("p1", "p2"))
    assert said(check_subtree_bounds(devs, frozenset())) == [
        ("p1", "devs"),
        ("p1", "ops"),
        ("p1", "qa"),
        ("p2", "devs"),
        ("p2", "ops"),
        ("p2", "qa"),
        ("q", "ops"),
        ("q", "qa"),
        ("r", "qa"),
    ]


def test_each_is_given_the_nodes_held_already() -> None:
    held = frozenset({NodePath(("acme",)), NodePath(("acme", "devs"))})
    (finding,) = check_subtree_bounds(thing("devs", wrapped_by=check("p")), held)
    assert finding.params["held"] == ",".join(sorted(str(node) for node in held))


def test_a_pass_through_with_no_checks_on_its_subtree_adds_nothing() -> None:
    plain = (Built(placed("plain", "p"), NodePath()),)
    assert check_subtree_bounds(thing("devs", wrapped_by=plain), frozenset()) == ()
    assert check_subtree_bounds(thing("devs"), frozenset()) == ()
