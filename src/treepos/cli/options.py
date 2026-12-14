"""The options commands share, each defined once and meaning the same in every command.

A setting of the run is a flag with an environment variable beside it, read when the flag isn't
given, through the same parser, so a flag wins over its variable and a bad value of either is a
bad argument. Every setting is read before a command runs (`with_variables`), and what live state
needs is checked as it's read: `plan` a credential, and `apply` the runner's (`live_source`,
`applied_to`), each with what its type needs. No value given for the credential is ever repeated,
nor a key's place: it could be a token pasted in the wrong place.
"""

import argparse
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

from treepos.pipeline.sign_in.credential import (
    KEY_PLACE,
    RawToken,
    RunnerCredential,
    TokenFile,
    TokenGh,
    TokenStdin,
    TokenVariable,
    app_installation,
    fine_grained_pat,
    key_variable,
)
from treepos.pipeline.sign_in.live import LiveGitHub, LiveSource, LiveStateFile
from treepos.pipeline.sign_in.settings import login, tree_id
from treepos.pipeline.tree.top_file import TOP_FILE


class SettingError(Exception):
    """A setting of the run that's missing, or given wrong: a bad argument, so the CLI exits 2."""


@dataclass(frozen=True)
class Setting:
    """A setting of the run: its flag, the variable that stands in for it, how either is read,
    and whether a command that takes it needs it."""

    flag: str
    variable: str
    parse: Callable[[str], object]
    help: str
    required: bool = False

    @property
    def dest(self) -> str:
        return self.flag.removeprefix("--").replace("-", "_")


def settings(parser: argparse.ArgumentParser, *each: Setting) -> None:
    """`each` setting, as a flag of `parser`'s command, read from its variable before the command
    runs, if the flag doesn't give it."""
    for setting in each:
        parser.add_argument(
            setting.flag, type=setting.parse, help=f"{setting.help}; else ${setting.variable}"
        )
    parser.set_defaults(settings=(*(parser.get_default("settings") or ()), *each))


def with_variables(arguments: argparse.Namespace, environ: Mapping[str, str]) -> None:
    """Each setting of `arguments`' command its flag doesn't give, read from its variable in
    `environ`; a `SettingError` if one is read wrong, or one needed is given neither way."""
    for setting in getattr(arguments, "settings", ()):
        if getattr(arguments, setting.dest) is None and setting.variable in environ:
            try:
                value = setting.parse(environ[setting.variable])
            except argparse.ArgumentTypeError as error:
                raise SettingError(f"{setting.variable}: {error}") from None
            setattr(arguments, setting.dest, value)
        if setting.required and getattr(arguments, setting.dest) is None:
            raise SettingError(f"{setting.help} is needed: {setting.flag} or {setting.variable}")


def top(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "top",
        type=Path,
        metavar="<top file>",
        help=f"the top file, which holds the org, of any name: {TOP_FILE} by convention",
    )


def _checked[T](parse: Callable[[str], T]) -> Callable[[str], T]:
    """`parse`, its `ValueError` a bad argument, saying what its message says."""

    def checked(text: str) -> T:
        try:
            return parse(text)
        except ValueError as error:
            raise argparse.ArgumentTypeError(str(error)) from None

    return checked


TREE_ID = Setting(
    "--tree-id", "TREEPOS_TREE_ID", _checked(tree_id), "the tree's ID, which every mark names", True
)


def live_state(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--live-state", type=Path, help="a live-state file, read instead of GitHub")


FINE_GRAINED_PAT = "fine_grained_pat"
APP_INSTALLATION = "app_installation"
FORMS = "env:<VAR>, file:<path>, stdin or gh"  # where a raw token may be
RUNNER_FORMS = f"{FINE_GRAINED_PAT} or {APP_INSTALLATION}"  # the runner's credential's types


def _form(text: str) -> str | RawToken:
    """The credential form `text` names: the runner's credential's type, or where a raw token is.
    `text` is never repeated: it could be a token pasted in the wrong place."""
    if text in (FINE_GRAINED_PAT, APP_INSTALLATION):
        return text
    if text.startswith("env:") and text != "env:":
        return TokenVariable(text[4:])
    if text.startswith("file:") and text != "file:":
        return TokenFile(Path(text[5:]))
    if text == "stdin":
        return TokenStdin()
    if text == "gh":
        return TokenGh()
    raise argparse.ArgumentTypeError(
        f"a credential is {RUNNER_FORMS}, or one of these forms, which say where a raw token is:"
        f" {FORMS}"
    )


def _account(text: str) -> str:
    """The machine account `text` names, never repeating it."""
    try:
        return login(text)
    except ValueError:
        raise argparse.ArgumentTypeError(
            "an account is a GitHub login: letters, digits and hyphens"
        ) from None


def _whole(text: str) -> int:
    """The ID `text` is, never repeating it."""
    if not (text.isascii() and text.isdigit()) or int(text) < 1:
        raise argparse.ArgumentTypeError("an ID is a whole number from 1")
    return int(text)


CREDENTIAL = Setting(
    "--credential",
    "TREEPOS_CREDENTIAL",
    _form,
    f"what GitHub is signed in to with: the runner's credential, {RUNNER_FORMS}, or where a raw"
    f" token is, {FORMS}",
)
ACCOUNT = Setting(
    "--account",
    "TREEPOS_ACCOUNT",
    _account,
    f"the machine account a {FINE_GRAINED_PAT} credential's tokens belong to",
)
APP_ID = Setting(
    "--app-id", "TREEPOS_APP_ID", _whole, f"the App an {APP_INSTALLATION} credential signs in as"
)
INSTALLATION_ID = Setting(
    "--installation-id",
    "TREEPOS_INSTALLATION_ID",
    _whole,
    f"the installation an {APP_INSTALLATION} credential signs in as",
)


def credential(parser: argparse.ArgumentParser) -> None:
    """The credential's settings, and where its keys are read, each key's flag repeated, tried in
    order."""
    settings(parser, CREDENTIAL, ACCOUNT, APP_ID, INSTALLATION_ID)
    place = _checked(key_variable)
    parser.add_argument(
        "--token",
        type=place,
        action="append",
        default=[],
        help=f"where a {FINE_GRAINED_PAT} credential's token is, {KEY_PLACE}; repeated, tried in"
        " order",
    )
    parser.add_argument(
        "--app-key",
        type=place,
        action="append",
        default=[],
        help=f"where an {APP_INSTALLATION} credential's private key is, {KEY_PLACE}; repeated,"
        " tried in order",
    )


def live_source(arguments: argparse.Namespace) -> LiveSource:
    """Where `arguments` say `plan` reads live state: the `--live-state` file, or live GitHub,
    signed in with the credential the run's settings give; a `SettingError` if they give none, or
    one without what its type needs."""
    if arguments.live_state is not None:
        return LiveStateFile(arguments.live_state)
    credential = _credential(arguments)
    if credential is None:
        raise SettingError(
            f"reading GitHub needs a credential: --credential {RUNNER_FORMS}, or {FORMS};"
            " or read a live-state file: --live-state <file>"
        )
    return LiveGitHub(credential)


def applied_to(arguments: argparse.Namespace) -> LiveStateFile | RunnerCredential:
    """What `arguments` say `apply` applies to: the `--live-state` file, or live GitHub, signed in
    with the runner's credential; a `SettingError` if the run's settings give no credential, a
    raw token, or one without what its type needs."""
    if arguments.live_state is not None:
        return LiveStateFile(arguments.live_state)
    credential = _credential(arguments)
    if not isinstance(credential, RunnerCredential):
        raise SettingError(
            f"applying to GitHub needs the runner's credential, never a raw token: --credential"
            f" {RUNNER_FORMS}; or apply to the live-state file: --live-state <file>"
        )
    return credential


def _needed(arguments: argparse.Namespace, setting: Setting) -> Any:
    """What `setting` is, which the credential's type needs; a `SettingError` if it's given
    neither way."""
    value = getattr(arguments, setting.dest)
    if value is None:
        raise SettingError(f"{setting.help} is needed: {setting.flag} or {setting.variable}")
    return value


def _credential(arguments: argparse.Namespace) -> RunnerCredential | RawToken | None:
    form = arguments.credential
    if form == FINE_GRAINED_PAT:
        account = _needed(arguments, ACCOUNT)
        if not arguments.token:
            raise SettingError(f"{FINE_GRAINED_PAT} needs at least one --token {KEY_PLACE}")
        return fine_grained_pat(account, arguments.token)
    if form == APP_INSTALLATION:
        app_id, installation_id = (_needed(arguments, s) for s in (APP_ID, INSTALLATION_ID))
        if not arguments.app_key:
            raise SettingError(f"{APP_INSTALLATION} needs at least one --app-key {KEY_PLACE}")
        return app_installation(app_id, installation_id, arguments.app_key)
    return cast(RawToken | None, form)  # `_form` gives a type's name, or a raw token


def result_file(command: str) -> str:
    """Where a command writes its result unless `--out` says otherwise, such as the plan's."""
    return f"treepos-{command}.json"


def out(parser: argparse.ArgumentParser, command: str) -> None:
    parser.add_argument(
        "--out", default=result_file(command), help="where the result goes; - for stdout"
    )


RUNNER_REPO_ID = "--runner-repo-id"


def runner_repo_id(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        RUNNER_REPO_ID,
        type=_whole,
        help="the runner repo's ID, so it's never removed, declared or not; the workflow passes"
        " its own",
    )


def github_output(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--github-output",
        type=Path,
        help="the file the workflow reads step outputs from; the workflow passes $GITHUB_OUTPUT",
    )


def run_id(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--run-id", help="the workflow run planning, recorded in the plan; the workflow passes it"
    )
