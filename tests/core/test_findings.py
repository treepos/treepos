"""A finding's summary."""

from treepos.core.codes import Code, Effect
from treepos.core.findings import Finding
from treepos.core.paths import NodePath


def test_a_summary_is_its_codes_template_filled_from_its_params() -> None:
    finding = Finding(Code.UNKNOWN_FIELD, NodePath(("acme",)), {"kind": "widget", "line": "0.1"})
    assert finding.summary == "isn't a field of widget 0.1"


def test_an_error_has_its_codes_effect_on_the_run() -> None:
    assert Finding(Code.RUNNER_OBJECT_INVALID, NodePath()).effect is Effect.RUN


def test_a_warning_has_no_effect_on_the_run() -> None:
    assert Finding(Code.NODE_HELD, NodePath()).effect is None
