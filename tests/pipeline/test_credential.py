"""Reading the text that holds a credential's token, from where its form says: never the token on
the command line. The GitHub adapter checks it's a token."""

import io
import subprocess
from pathlib import Path
from typing import Any

import pytest

from treepos.adapters.host.secrets import HostSecrets
from treepos.pipeline.credential import TokenText, read_token
from treepos.pipeline.errors import BootstrapError

TOKEN = "ghp_0123456789abcdef"  # shaped as a token is, to show it's never echoed


def gh_says(out: str, *, code: int = 0) -> object:
    def run(args: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        assert args == ["gh", "auth", "token"]
        return subprocess.CompletedProcess(args, code, stdout=out, stderr="not logged in")

    return run


def read(form: str, **sources: Any) -> TokenText:
    """The text that holds the token `form` names, read from the host's `sources`, and where."""
    return read_token(form, secrets=HostSecrets(**sources))


def refused(form: str, **sources: object) -> str:
    """What reading `form` says, which never holds the token."""
    with pytest.raises(BootstrapError) as raised:
        read(form, **sources)
    message = str(raised.value)
    assert TOKEN not in message
    assert TOKEN not in repr(raised.value.__cause__)
    return message


def test_an_environment_variable_holds_the_token() -> None:
    held = read("env:TOKEN", environ={"TOKEN": f"{TOKEN}\n"})
    assert held == (f"{TOKEN}\n", "the environment variable --credential names")


def test_an_unset_variable_holds_nothing() -> None:
    assert read("env:TOKEN", environ={})[0] == ""


def test_a_token_pasted_as_a_variables_name_is_never_echoed() -> None:
    assert TOKEN not in read(f"env:{TOKEN}", environ={})[1]


def test_a_file_holds_the_token(tmp_path: Path) -> None:
    (tmp_path / "token").write_text(TOKEN, encoding="utf-8")
    assert read(f"file:{tmp_path / 'token'}") == (TOKEN, "the file --credential names")


def test_a_token_pasted_as_a_files_path_is_never_echoed() -> None:
    assert "can't be read" in refused(f"file:{TOKEN}")


def test_standard_input_holds_the_token() -> None:
    assert read("stdin", stdin=io.StringIO(f"{TOKEN}\n")) == (f"{TOKEN}\n", "standard input")


def test_ghs_login_holds_the_token() -> None:
    assert read("gh", run=gh_says(f"{TOKEN}\n")) == (f"{TOKEN}\n", "gh auth token")


def test_what_keeps_the_host_from_giving_a_token_is_a_bootstrap_error() -> None:
    assert "gh auth token failed: not logged in" in refused("gh", run=gh_says("", code=1))


def test_the_runners_credential_isnt_read_yet_and_says_what_to_pass() -> None:
    assert "env:<VAR>, file:<path>, stdin or gh" in refused("runner")


@pytest.mark.parametrize("form", [TOKEN, "env:", "file:"])
def test_anything_but_a_form_is_refused(form: str) -> None:
    assert "one of these forms" in refused(form, environ={})
