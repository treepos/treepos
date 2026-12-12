"""The options commands share, each defined once and meaning the same in every command."""

import argparse
from pathlib import Path

from treepos.pipeline.credential import RawToken, TokenFile, TokenGh, TokenStdin, TokenVariable
from treepos.pipeline.errors import BootstrapError, Instead
from treepos.pipeline.runner_folder import RUNNER_FILE


def runner(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--runner",
        type=Path,
        required=True,
        help=f"the runner file, of any name: {RUNNER_FILE} by convention",
    )


def live_state(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--live-state", type=Path, help="a live-state file, read instead of GitHub")


FORMS = "env:<VAR>, file:<path>, stdin or gh"  # where a raw token may be
RUNNER = "runner"  # the runner object's own credential


def credential(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--credential",
        type=_raw_token,
        default=None,
        help=f"what GitHub is read with: {RUNNER}, the runner object's credential, or where a raw"
        f" token is, {FORMS}",
    )


def _raw_token(text: str) -> RawToken | None:
    """Where the raw token `text` says it is, or none for the runner object's own credential.
    `text` is never repeated: it could be a token pasted in the wrong place."""
    if text.startswith("env:") and text != "env:":
        return TokenVariable(text[4:])
    if text.startswith("file:") and text != "file:":
        return TokenFile(Path(text[5:]))
    if text == "stdin":
        return TokenStdin()
    if text == "gh":
        return TokenGh()
    if text == RUNNER:
        return None
    raise argparse.ArgumentTypeError(
        f"a credential is {RUNNER}, or one of these forms, which say where a raw token is: {FORMS}"
    )


_INSTEAD = {
    Instead.RAW_TOKEN: f"or read with a raw token: --credential {FORMS}",
    Instead.LIVE_STATE_FILE: "or apply to the live-state file: --live-state <file>",
}


def said(error: BootstrapError) -> str:
    """What `error` says, and the option that does what it says could be done instead."""
    return str(error) if error.instead is None else f"{error}; {_INSTEAD[error.instead]}"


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
        type=_repo_id,
        help="the runner repo's ID, so it's never removed, declared or not; the workflow passes"
        " its own",
    )


def _repo_id(text: str) -> int:
    if not text.isdigit() or int(text) < 1:
        raise argparse.ArgumentTypeError(f"{text!r} isn't a repo's ID")
    return int(text)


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
