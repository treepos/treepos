"""The catalogue of finding codes."""

import pytest

from treepos.core.codes import Code, Effect, Severity

ERRORS = [code for code in Code if code.info.severity is Severity.ERROR]
NOT_ERRORS = [code for code in Code if code not in ERRORS]


@pytest.mark.parametrize("code", ERRORS)
def test_an_error_does_more_than_report(code: Code) -> None:
    assert code.info.effect is not Effect.REPORT


@pytest.mark.parametrize("code", NOT_ERRORS)
def test_a_warning_or_info_only_reports(code: Code) -> None:
    assert code.info.effect is Effect.REPORT


def test_no_code_names_a_command_line_option_as_the_cli_does_that() -> None:
    assert not any("--" in code.info.summary for code in Code)
