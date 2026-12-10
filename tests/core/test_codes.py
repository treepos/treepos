"""The catalogue of finding codes."""

import pytest

from treepos.core.codes import Code, Effect, Severity

WARNINGS = [code for code in Code if code.info.severity is Severity.WARNING]


@pytest.mark.parametrize("code", [code for code in Code if code not in WARNINGS])
def test_an_error_does_more_than_report(code: Code) -> None:
    assert code.info.effect is not Effect.REPORT


def test_a_broken_runner_object_stops_the_run() -> None:
    info = Code.RUNNER_OBJECT_INVALID.info
    assert (info.severity, info.effect) == (Severity.ERROR, Effect.RUN)


@pytest.mark.parametrize("code", WARNINGS)
def test_a_warning_only_reports(code: Code) -> None:
    assert code.info.effect is Effect.REPORT


def test_no_code_names_a_command_line_option_as_the_cli_does_that() -> None:
    assert not any("--" in code.info.summary for code in Code)
