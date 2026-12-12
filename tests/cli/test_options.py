"""The options commands share: where a raw token is, and the option a run that can't start could
be given instead."""

import argparse
from pathlib import Path

import pytest

from treepos.cli import options
from treepos.pipeline.credential import TokenFile, TokenGh, TokenStdin, TokenVariable
from treepos.pipeline.errors import BootstrapError, Instead

TOKEN = "ghp_0123456789abcdef"  # shaped as a token is, to show it's never echoed


def parser() -> argparse.ArgumentParser:
    made = argparse.ArgumentParser(prog="treepos plan")
    options.credential(made)
    return made


@pytest.mark.parametrize(
    ("given", "raw"),
    [
        (None, None),
        ("runner", None),
        ("env:GITHUB_TOKEN", TokenVariable("GITHUB_TOKEN")),
        ("file:token.txt", TokenFile(Path("token.txt"))),
        ("stdin", TokenStdin()),
        ("gh", TokenGh()),
    ],
    ids=["none", "runner", "env", "file", "stdin", "gh"],
)
def test_a_credential_names_the_runners_own_or_where_a_raw_token_is(
    given: str | None, raw: object
) -> None:
    arguments = [] if given is None else ["--credential", given]
    assert parser().parse_args(arguments).credential == raw


@pytest.mark.parametrize("given", [TOKEN, "env:", "file:"], ids=["a token", "env:", "file:"])
def test_anything_else_is_a_usage_error_never_echoed(
    given: str, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as exited:
        parser().parse_args(["--credential", given])
    said = capsys.readouterr().err
    assert exited.value.code == 2
    assert "env:<VAR>, file:<path>, stdin or gh" in said
    assert TOKEN not in said


@pytest.mark.parametrize(
    ("instead", "says"),
    [
        (None, "it can't"),
        (Instead.RAW_TOKEN, "it can't; or read with a raw token: --credential env:<VAR>, file:"),
        (Instead.LIVE_STATE_FILE, "it can't; or apply to the live-state file: --live-state <file>"),
    ],
    ids=["nothing", "a raw token", "a live-state file"],
)
def test_a_run_that_cant_start_says_the_option_that_does_what_it_could_instead(
    instead: Instead | None, says: str
) -> None:
    assert options.said(BootstrapError("it can't", instead=instead)).startswith(says)


def test_each_thing_a_run_could_do_instead_has_an_option_that_does_it() -> None:
    for instead in Instead:  # one added without its option would raise here
        options.said(BootstrapError("it can't", instead=instead))
