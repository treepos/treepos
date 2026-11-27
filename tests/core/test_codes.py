"""The catalogue of finding codes."""

import pytest

from treepos.core.codes import Code, Effect, Severity

WARNINGS = [code for code in Code if code.info.severity is Severity.WARNING]


@pytest.mark.parametrize("code", [code for code in Code if code not in WARNINGS])
def test_every_error_code_so_far_holds_its_node(code: Code) -> None:
    assert code.info.effect is Effect.NODE


@pytest.mark.parametrize("code", WARNINGS)
def test_a_warning_only_reports(code: Code) -> None:
    assert code.info.effect is Effect.REPORT
