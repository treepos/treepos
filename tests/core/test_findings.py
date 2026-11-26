"""A finding's summary."""

from treepos.core.codes import Code
from treepos.core.findings import Finding
from treepos.core.paths import NodePath


def test_a_summary_is_its_codes_template_filled_from_its_params() -> None:
    finding = Finding(Code.UNKNOWN_FIELD, NodePath(("acme",)), {"kind": "widget", "line": "0.1"})
    assert finding.summary == "isn't a field of widget 0.1"
