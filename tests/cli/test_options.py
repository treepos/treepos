"""The options commands share: the run's settings, each a flag or else its variable; the
credential, the runner's or where a raw token is, and where its keys are; and the option a run
that can't start could be given instead."""

import argparse
from pathlib import Path

import pytest

from treepos.cli import options
from treepos.pipeline.sign_in.credential import (
    RawToken,
    TokenFile,
    TokenGh,
    TokenStdin,
    TokenVariable,
    app_installation,
    fine_grained_pat,
)
from treepos.pipeline.sign_in.live import LiveGitHub, LiveSource, LiveStateFile

TOKEN = "ghp_0123456789abcdef"  # shaped as a token is, to show it's never echoed


def parser() -> argparse.ArgumentParser:
    made = argparse.ArgumentParser(prog="treepos plan")
    options.settings(made, options.TREE_ID)
    options.credential(made)
    options.live_state(made)
    return made


def parsed(*arguments: str, environ: dict[str, str] | None = None) -> argparse.Namespace:
    """`arguments` parsed, each setting read before a command runs that they don't give read from
    `environ`, the tree's ID given there unless it says otherwise."""
    read = parser().parse_args(list(arguments))
    options.with_variables(read, {"TREEPOS_TREE_ID": "812044"} | (environ or {}))
    return read


def source(*arguments: str, environ: dict[str, str] | None = None) -> LiveSource:
    """Where `arguments`, with `environ`, say live state is read."""
    return options.live_source(parsed(*arguments, environ=environ))


def test_a_setting_is_its_flag_or_else_its_variable_and_the_flag_wins() -> None:
    assert parsed().tree_id == "812044"
    assert parsed("--tree-id", "4f1c2e9a").tree_id == "4f1c2e9a"


def test_a_setting_a_command_needs_given_neither_way_is_a_setting_error() -> None:
    read = parser().parse_args([])
    with pytest.raises(options.SettingError, match="--tree-id or TREEPOS_TREE_ID"):
        options.with_variables(read, {})


def test_a_variable_read_wrong_is_a_setting_error_naming_the_variable() -> None:
    with pytest.raises(options.SettingError, match="TREEPOS_TREE_ID: 'Acme' isn't a tree ID"):
        parsed(environ={"TREEPOS_TREE_ID": "Acme"})


def test_a_flag_read_wrong_is_a_usage_error(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exited:
        parser().parse_args(["--tree-id", "Acme"])
    assert exited.value.code == 2
    assert "isn't a tree ID" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("given", "raw"),
    [
        ("env:GITHUB_TOKEN", TokenVariable("GITHUB_TOKEN")),
        ("file:token.txt", TokenFile(Path("token.txt"))),
        ("stdin", TokenStdin()),
        ("gh", TokenGh()),
    ],
    ids=["env", "file", "stdin", "gh"],
)
def test_a_raw_token_is_named_by_where_it_is(given: str, raw: RawToken) -> None:
    assert source("--credential", given) == LiveGitHub(raw)
    assert source(environ={"TREEPOS_CREDENTIAL": given}) == LiveGitHub(raw)


def test_reading_github_with_no_credential_is_a_setting_error_saying_what_to_give() -> None:
    with pytest.raises(options.SettingError, match="needs a credential: --credential") as raised:
        source()
    assert str(raised.value).endswith("or read a live-state file: --live-state <file>")


def applied_to(*arguments: str) -> object:
    """What `arguments` say `apply` applies to."""
    return options.applied_to(parsed(*arguments))


def test_apply_is_given_the_live_state_file_or_the_runners_credential() -> None:
    assert applied_to("--live-state", "github.yaml") == LiveStateFile(Path("github.yaml"))
    pat = ["--credential", "fine_grained_pat", "--token", "env:T"]
    assert applied_to(*pat) == fine_grained_pat(["T"])


@pytest.mark.parametrize(
    "arguments", [[], ["--credential", "gh"]], ids=["no credential", "a raw token"]
)
def test_apply_without_the_runners_credential_is_a_setting_error_saying_what_to_give(
    arguments: list[str],
) -> None:
    with pytest.raises(options.SettingError, match="credential, never a raw token") as raised:
        applied_to(*arguments)
    assert str(raised.value).endswith("or apply to the live-state file: --live-state <file>")


def test_a_fine_grained_pat_is_each_token_in_order() -> None:
    tokens = ["--token", "env:FIRST", "--token", "env:NEXT"]
    made = source("--credential", "fine_grained_pat", *tokens)
    assert made == LiveGitHub(fine_grained_pat(["FIRST", "NEXT"]))


def test_an_app_installation_is_its_app_its_installation_and_each_key() -> None:
    environ = {"TREEPOS_CREDENTIAL": "app_installation", "TREEPOS_APP_ID": "123"}
    made = source("--installation-id", "456", "--app-key", "env:APP_KEY", environ=environ)
    assert made == LiveGitHub(app_installation(123, 456, ["APP_KEY"]))


@pytest.mark.parametrize(
    ("arguments", "says"),
    [
        (["--credential", "fine_grained_pat"], "at least one --token"),
        (["--credential", "app_installation", "--app-key", "env:K"], "--app-id or TREEPOS_APP_ID"),
        (
            ["--credential", "app_installation", "--app-id", "1", "--app-key", "env:K"],
            "installation an app_installation credential signs in as is needed:"
            " --installation-id or TREEPOS_INSTALLATION_ID",
        ),
        (
            ["--credential", "app_installation", "--app-id", "1", "--installation-id", "2"],
            "at least one --app-key",
        ),
    ],
    ids=["no token", "no App", "no installation", "no App key"],
)
def test_the_runners_credential_without_what_its_type_needs_is_a_setting_error(
    arguments: list[str], says: str
) -> None:
    with pytest.raises(options.SettingError, match=says):
        source(*arguments)


def test_a_live_state_file_needs_no_credential() -> None:
    assert source("--live-state", "github.yaml") == LiveStateFile(Path("github.yaml"))


def test_every_setting_is_read_before_the_run_so_one_its_credential_doesnt_take_is_too() -> None:
    with pytest.raises(options.SettingError, match="TREEPOS_APP_ID: an ID is"):
        source("--credential", "gh", environ={"TREEPOS_APP_ID": "not an ID"})


@pytest.mark.parametrize(
    "arguments",
    [
        ["--credential", TOKEN],
        ["--credential", "env:"],
        ["--credential", "file:"],
        ["--token", TOKEN],
        ["--app-key", TOKEN],
        ["--app-id", TOKEN],
        ["--installation-id", TOKEN],
    ],
    ids=[
        "a token as the credential",
        "env:",
        "file:",
        "as a --token",
        "as an --app-key",
        "as the App's ID",
        "as its installation's",
    ],
)
def test_anything_else_is_a_usage_error_never_echoed(
    arguments: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as exited:
        parser().parse_args(arguments)
    assert exited.value.code == 2
    assert TOKEN not in capsys.readouterr().err


@pytest.mark.parametrize(
    ("environ", "says"),
    [
        ({"TREEPOS_CREDENTIAL": TOKEN}, "TREEPOS_CREDENTIAL: a credential is"),
        (
            {"TREEPOS_CREDENTIAL": "app_installation", "TREEPOS_APP_ID": TOKEN},
            "TREEPOS_APP_ID: an ID is a whole number",
        ),
    ],
    ids=["the credential", "the App's ID"],
)
def test_a_credential_variable_read_wrong_is_a_setting_error_never_echoed(
    environ: dict[str, str], says: str
) -> None:
    with pytest.raises(options.SettingError, match=says) as raised:
        source("--token", "env:T", "--app-key", "env:K", environ=environ)
    assert TOKEN not in str(raised.value)


@pytest.mark.parametrize("text", ["0", "-1", "²"], ids=["zero", "negative", "a superscript"])
def test_an_id_is_a_whole_number_from_1_in_ascii_digits(text: str) -> None:
    environ = {"TREEPOS_CREDENTIAL": "app_installation", "TREEPOS_APP_ID": text}
    with pytest.raises(options.SettingError, match="an ID is a whole number from 1"):
        source("--app-key", "env:K", environ=environ)


def test_an_id_given_empty_as_a_flag_is_a_bad_argument() -> None:
    with pytest.raises(SystemExit):
        parsed("--app-id", "")


@pytest.mark.parametrize("variable", ["TREEPOS_APP_ID", "TREEPOS_INSTALLATION_ID"])
def test_a_variable_thats_empty_isnt_given_as_a_workflow_input_left_empty_sets_it(
    variable: str,
) -> None:
    read = parsed("--credential", "fine_grained_pat", environ={variable: ""})
    assert (read.app_id, read.installation_id) == (None, None)


def test_a_needed_setting_whose_variable_is_empty_is_needed() -> None:
    read = parser().parse_args([])
    with pytest.raises(options.SettingError, match="--tree-id or TREEPOS_TREE_ID"):
        options.with_variables(read, {"TREEPOS_TREE_ID": ""})
