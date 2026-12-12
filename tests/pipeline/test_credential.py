"""Reading the text that holds a raw token, from where it is, never naming it. The GitHub adapter
checks it's a token."""

import io
import subprocess
from pathlib import Path
from typing import Any

import pytest

from treepos.adapters.host.secrets import HostSecrets
from treepos.pipeline.credential import (
    RawToken,
    TokenFile,
    TokenGh,
    TokenStdin,
    TokenText,
    TokenVariable,
    read_token,
)
from treepos.pipeline.errors import BootstrapError

TOKEN = "ghp_0123456789abcdef"  # shaped as a token is, to show it's never echoed


def gh_says(out: str, *, code: int = 0) -> object:
    def run(args: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        assert args == ["gh", "auth", "token"]
        return subprocess.CompletedProcess(args, code, stdout=out, stderr="not logged in")

    return run


def read(raw: RawToken, **sources: Any) -> TokenText:
    """The text that holds the raw token `raw`, read from the host's `sources`, and where."""
    return read_token(raw, secrets=HostSecrets(**sources))


def refused(raw: RawToken, **sources: object) -> str:
    """What reading `raw` says, which never holds the token."""
    with pytest.raises(BootstrapError) as raised:
        read(raw, **sources)
    message = str(raised.value)
    assert TOKEN not in message
    assert TOKEN not in repr(raised.value.__cause__)
    return message


def test_an_environment_variable_holds_the_token() -> None:
    held = read(TokenVariable("TOKEN"), environ={"TOKEN": f"{TOKEN}\n"})
    assert held == (f"{TOKEN}\n", "the raw token's environment variable")


def test_an_unset_variable_holds_nothing() -> None:
    assert read(TokenVariable("TOKEN"), environ={})[0] == ""


def test_a_token_pasted_as_a_variables_name_is_never_echoed() -> None:
    assert TOKEN not in read(TokenVariable(TOKEN), environ={})[1]
    assert TOKEN not in repr(TokenVariable(TOKEN))


def test_a_file_holds_the_token(tmp_path: Path) -> None:
    (tmp_path / "token").write_text(TOKEN, encoding="utf-8")
    assert read(TokenFile(tmp_path / "token")) == (TOKEN, "the raw token's file")


def test_a_token_pasted_as_a_files_path_is_never_echoed() -> None:
    assert "can't be read" in refused(TokenFile(Path(TOKEN)))
    assert TOKEN not in repr(TokenFile(Path(TOKEN)))


def test_standard_input_holds_the_token() -> None:
    assert read(TokenStdin(), stdin=io.StringIO(f"{TOKEN}\n")) == (f"{TOKEN}\n", "standard input")


def test_ghs_login_holds_the_token() -> None:
    assert read(TokenGh(), run=gh_says(f"{TOKEN}\n")) == (f"{TOKEN}\n", "gh auth token")


def test_what_keeps_the_host_from_giving_a_token_is_a_bootstrap_error() -> None:
    assert "gh auth token failed: not logged in" in refused(TokenGh(), run=gh_says("", code=1))
