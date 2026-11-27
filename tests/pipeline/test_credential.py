"""Reading a credential's token, from where its form says: never the token on the command line."""

import io
import os
import subprocess
from pathlib import Path

import pytest

from treepos.pipeline.credential import read_token
from treepos.pipeline.errors import BootstrapError

TOKEN = "ghp_0123456789abcdef"  # shaped as a token is, to show it's never echoed


def gh_says(out: str, *, code: int = 0) -> object:
    def run(args: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        assert args == ["gh", "auth", "token"]
        return subprocess.CompletedProcess(args, code, stdout=out, stderr="not logged in")

    return run


def gh_missing(args: list[str], **_: object) -> subprocess.CompletedProcess[str]:
    raise FileNotFoundError(2, "No such file or directory", "gh")


def read(form: str, tmp_path: Path, **sources: object) -> str:
    return read_token(form, repo=tmp_path / "repo", **sources)  # type: ignore[arg-type]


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


def test_a_file_is_found_from_the_working_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    private(tmp_path / "token", TOKEN)
    monkeypatch.chdir(tmp_path)
    assert read("file:token", tmp_path) == TOKEN


def test_a_file_in_the_repos_working_copy_is_refused(tmp_path: Path) -> None:
    (tmp_path / "repo").mkdir()
    path = private(tmp_path / "repo" / "token", TOKEN)
    assert "inside the repo" in refused(f"file:{path}", tmp_path)


def test_a_link_in_the_repo_to_a_file_outside_it_is_the_file_it_reaches(tmp_path: Path) -> None:
    (tmp_path / "repo").mkdir()
    link = tmp_path / "repo" / "token"
    try:
        link.symlink_to(private(tmp_path / "token", TOKEN))
    except OSError as error:  # Windows makes one only with developer mode or admin rights
        pytest.skip(f"this system can't make a symlink: {error}")
    assert read(f"file:{link}", tmp_path) == TOKEN


@pytest.mark.skipif(os.name == "nt", reason="Windows files have no group or world bits to check")
@pytest.mark.parametrize("mode", [0o644, 0o620], ids=["read", "write"])
def test_a_file_others_may_read_or_write_is_refused(tmp_path: Path, mode: int) -> None:
    path = tmp_path / "token"
    path.write_text(TOKEN, encoding="utf-8")
    path.chmod(mode)
    assert "others may read or write" in refused(f"file:{path}", tmp_path)


def test_a_token_pasted_as_a_files_path_is_never_echoed(tmp_path: Path) -> None:
    assert "can't be read" in refused(f"file:{TOKEN}", tmp_path)


def test_a_file_that_isnt_utf8_is_a_bootstrap_error(tmp_path: Path) -> None:
    path = private(tmp_path / "token", b"\xff\xfe")
    assert "isn't UTF-8" in refused(f"file:{path}", tmp_path)


def test_standard_input_holds_the_token(tmp_path: Path) -> None:
    assert read("stdin", tmp_path, stdin=io.StringIO(f"{TOKEN}\n")) == TOKEN


def test_empty_standard_input_holds_no_token(tmp_path: Path) -> None:
    assert "holds no token" in refused("stdin", tmp_path, stdin=io.StringIO(""))


def test_ghs_login_holds_the_token(tmp_path: Path) -> None:
    assert read("gh", tmp_path, run=gh_says(f"{TOKEN}\n")) == TOKEN


@pytest.mark.parametrize(
    ("run", "says"),
    [
        (gh_says("", code=1), "gh auth token failed: not logged in"),
        (gh_says(""), "gh auth token holds no token"),
        (gh_missing, "gh auth token couldn't run"),
    ],
    ids=["not logged in", "no answer", "not installed"],
)
def test_gh_without_a_token_is_a_bootstrap_error(tmp_path: Path, run: object, says: str) -> None:
    assert says in refused("gh", tmp_path, run=run)


def test_the_runners_credential_isnt_read_yet_and_says_what_to_pass(tmp_path: Path) -> None:
    assert "env:<VAR>, file:<path>, stdin or gh" in refused("runner", tmp_path)


@pytest.mark.parametrize("form", [TOKEN, "env:", "file:"])
def test_anything_but_a_form_is_refused(tmp_path: Path, form: str) -> None:
    assert "one of these forms" in refused(form, tmp_path, environ={})
