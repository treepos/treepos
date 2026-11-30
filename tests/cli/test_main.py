"""The command line's entry: a command and its arguments, or a usage error that exits 2."""

from importlib.metadata import version

import pytest

from treepos.cli.main import main


def test_no_command_is_a_usage_error(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([]) == 2
    assert "usage" in capsys.readouterr().err


def test_an_unknown_command_is_a_usage_error() -> None:
    assert main(["deploy"]) == 2


def test_an_unknown_option_is_a_usage_error() -> None:
    assert main(["plan", "--colour"]) == 2


def test_help_exits_0(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["plan", "--help"]) == 0
    assert "--live-state" in capsys.readouterr().out


def test_version_says_which_treepos_this_is(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--version"]) == 0
    assert capsys.readouterr().out == f"treepos {version('treepos')}\n"
