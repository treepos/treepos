"""Reading a credential's token, from where its form says: never the token on the command line."""

import io
import subprocess
from pathlib import Path
from typing import Any

import pytest

from treepos.adapters.host.secrets import HostSecrets
from treepos.pipeline.credential import read_token
from treepos.pipeline.errors import BootstrapError

TOKEN = "ghp_0123456789abcdef"  # shaped as a token is, to show it's never echoed


def gh_says(out: str, *, code: int = 0) -> object:
    def run(args: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        assert args == ["gh", "auth", "token"]
        return subprocess.CompletedProcess(args, code, stdout=out, stderr="not logged in")

    return run


def read(form: str, tmp_path: Path, **sources: Any) -> str:
    """The token `form` names, read from the host's `sources`."""
    return read_token(form, repo=tmp_path / "repo", secrets=HostSecrets(**sources))


def refused(form: str, tmp_path: Path, **sources: object) -> str:
    """What reading `form` says, which never holds the token."""
    with pytest.raises(BootstrapError) as raised:
        read(form, tmp_path, **sources)
    message = str(raised.value)
    assert TOKEN not in message
    assert TOKEN not in repr(raised.value.__cause__)
    return message


def private(path: Path, text: str | bytes) -> Path:
    if isinstance(text, bytes):
        path.write_bytes(text)
    else:
        path.write_text(text, encoding="utf-8")
    path.chmod(0o600)
    return path


def test_an_environment_variable_holds_the_token(tmp_path: Path) -> None:
    assert read("env:TOKEN", tmp_path, environ={"TOKEN": f"{TOKEN}\n"}) == TOKEN


@pytest.mark.parametrize("environ", [{}, {"TOKEN": "  "}], ids=["unset", "blank"])
def test_an_unset_or_blank_variable_is_a_bootstrap_error(
    tmp_path: Path, environ: dict[str, str]
) -> None:
    assert "holds no token" in refused("env:TOKEN", tmp_path, environ=environ)


def test_a_token_pasted_as_a_variables_name_is_never_echoed(tmp_path: Path) -> None:
    assert "--credential names" in refused(f"env:{TOKEN}", tmp_path, environ={})


@pytest.mark.parametrize("held", [f"{TOKEN} extra", f"{TOKEN}\nsecond", f"{TOKEN}\x07"])
def test_a_token_that_isnt_one_line_without_spaces_is_refused_unechoed(
    tmp_path: Path, held: str
) -> None:
    assert "one line, with no spaces" in refused("env:T", tmp_path, environ={"T": held})


def test_a_file_holds_the_token(tmp_path: Path) -> None:
    assert read(f"file:{private(tmp_path / 'token', TOKEN)}", tmp_path) == TOKEN


def test_a_file_in_the_repos_working_copy_is_refused_never_naming_it(tmp_path: Path) -> None:
    (tmp_path / "repo").mkdir()
    path = private(tmp_path / "repo" / "token", TOKEN)
    message = refused(f"file:{path}", tmp_path)
    assert "the token file --credential names is inside the repo's working copy" in message
    assert str(path) not in message


def test_a_token_pasted_as_a_files_path_is_never_echoed(tmp_path: Path) -> None:
    assert "can't be read" in refused(f"file:{TOKEN}", tmp_path)


def test_standard_input_holds_the_token(tmp_path: Path) -> None:
    assert read("stdin", tmp_path, stdin=io.StringIO(f"{TOKEN}\n")) == TOKEN


def test_empty_standard_input_holds_no_token(tmp_path: Path) -> None:
    assert "holds no token" in refused("stdin", tmp_path, stdin=io.StringIO(""))


def test_ghs_login_holds_the_token(tmp_path: Path) -> None:
    assert read("gh", tmp_path, run=gh_says(f"{TOKEN}\n")) == TOKEN


def test_gh_giving_no_token_holds_none(tmp_path: Path) -> None:
    assert "gh auth token holds no token" in refused("gh", tmp_path, run=gh_says(""))


def test_what_keeps_the_host_from_giving_a_token_is_a_bootstrap_error(tmp_path: Path) -> None:
    assert "gh auth token failed: not logged in" in refused("gh", tmp_path, run=gh_says("", code=1))


def test_the_runners_credential_isnt_read_yet_and_says_what_to_pass(tmp_path: Path) -> None:
    assert "env:<VAR>, file:<path>, stdin or gh" in refused("runner", tmp_path)


@pytest.mark.parametrize("form", [TOKEN, "env:", "file:"])
def test_anything_but_a_form_is_refused(tmp_path: Path, form: str) -> None:
    assert "one of these forms" in refused(form, tmp_path, environ={})
