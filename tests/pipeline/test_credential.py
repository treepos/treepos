"""What a run signs in with: the runner's credential, as its settings give it, and the text that
holds a raw token, read from where it is, never naming it. The GitHub adapter checks it's a
token."""

import io
import subprocess
from pathlib import Path
from typing import Any

import pytest

from treepos.adapters.host.secrets import HostSecrets
from treepos.pipeline.credential import (
    RawToken,
    RunnerCredential,
    TokenFile,
    TokenGh,
    TokenStdin,
    TokenText,
    TokenVariable,
    app_installation,
    fine_grained_pat,
    key_variable,
    read_token,
)
from treepos.pipeline.errors import BootstrapError
from treepos.ports.sign_in import AppInstallation, FineGrainedPat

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


def test_a_fine_grained_pat_is_its_accounts_keys_in_order() -> None:
    made = fine_grained_pat("acme-treepos", ["FIRST", "NEXT"])
    assert made == RunnerCredential(FineGrainedPat("acme-treepos"), ("FIRST", "NEXT"))


def test_a_fine_grained_pats_account_is_a_login() -> None:
    with pytest.raises(ValueError, match="isn't a GitHub login"):
        fine_grained_pat("acme treepos", ["KEY"])


def test_an_app_installation_is_its_app_its_installation_if_given_and_its_keys() -> None:
    made = app_installation(123, None, ["APP_KEY"])
    assert made == RunnerCredential(AppInstallation(123, None), ("APP_KEY",))


def test_a_keys_place_names_the_variable_it_is_in() -> None:
    assert key_variable("env:TREEPOS_TOKEN") == "TREEPOS_TOKEN"


@pytest.mark.parametrize("place", [TOKEN, "env:", f"file:{TOKEN}", "TREEPOS_TOKEN"])
def test_a_place_that_isnt_a_variable_is_refused_never_repeated(place: str) -> None:
    with pytest.raises(ValueError, match="a key's place is env:<VAR>") as raised:
        key_variable(place)
    assert TOKEN not in str(raised.value)


@pytest.mark.parametrize("place", ["env:GITHUB_TOKEN", "env:github_token"])
def test_a_variable_only_github_sets_is_refused(place: str) -> None:
    with pytest.raises(ValueError, match="starts with GITHUB_"):
        key_variable(place)
