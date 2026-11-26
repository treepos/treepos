"""The catalogue of finding codes."""

import pytest

from treepos.core.codes import Code, Effect, Severity


@pytest.mark.parametrize("code", list(Code))
def test_every_code_is_an_error_that_holds_its_node(code: Code) -> None:
    # True of every code so far; a code with another severity or effect gets its own test.
    assert (code.info.severity, code.info.effect) == (Severity.ERROR, Effect.NODE)
