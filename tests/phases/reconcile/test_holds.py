"""Holds: a node with an error that holds it, and everything below it, plans nothing."""

from treepos.core.codes import Code
from treepos.core.findings import Finding
from treepos.core.paths import NodePath
from treepos.phases.reconcile.holds import held, is_held, reported

ACME = NodePath(("acme",))
PLATFORM, ML = ACME.child("platform"), ACME.child("platform").child("ml")


def test_only_an_error_whose_effect_is_its_node_holds_it() -> None:
    findings = [
        Finding(Code.SCHEMA_INVALID, PLATFORM, {"problem": "x"}),
        Finding(Code.RUNNER_REPO_UNNAMED, ACME),  # a warning holds nothing
    ]
    assert held(findings) == {PLATFORM: (Code.SCHEMA_INVALID,)}


def test_each_held_node_keeps_its_codes_once_each_in_the_order_found() -> None:
    findings = [
        Finding(Code.SCHEMA_INVALID, PLATFORM, {"problem": "a"}),
        Finding(Code.REF_UNREADABLE, PLATFORM, {"file": "f", "problem": "b"}),
        Finding(Code.SCHEMA_INVALID, PLATFORM, {"problem": "c"}),
    ]
    assert held(findings) == {PLATFORM: (Code.SCHEMA_INVALID, Code.REF_UNREADABLE)}


def test_a_node_is_held_at_or_below_a_held_one_never_above_or_beside_it() -> None:
    holds = {PLATFORM: (Code.SCHEMA_INVALID,)}
    assert (is_held(PLATFORM, holds), is_held(ML, holds)) == (True, True)
    assert (is_held(ACME, holds), is_held(ACME.child("data"), holds)) == (False, False)


def test_the_root_held_holds_every_node() -> None:
    assert is_held(ML, {NodePath(()): (Code.SCHEMA_INVALID,)})


def test_each_held_node_is_reported_once_with_its_codes() -> None:
    holds = {PLATFORM: (Code.SCHEMA_INVALID, Code.REF_UNREADABLE)}
    [finding] = reported(holds)
    assert (finding.code, finding.node) == (Code.NODE_HELD, PLATFORM)
    assert finding.params == {"codes": "schema_invalid, ref_unreadable"}
