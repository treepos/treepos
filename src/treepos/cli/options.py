"""The options commands share, each defined once and meaning the same in every command."""

import argparse
from pathlib import Path

from treepos.pipeline.credential import FORMS, RUNNER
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


def credential(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--credential",
        default=RUNNER,
        help=f"what GitHub is read with: {RUNNER}, the runner object's credential, or where a raw"
        f" token is, {FORMS}",
    )


def result_file(command: str) -> str:
    """Where a command writes its result unless `--out` says otherwise, such as the plan's."""
    return f"treepos-{command}.json"


def out(parser: argparse.ArgumentParser, command: str) -> None:
    parser.add_argument(
        "--out", default=result_file(command), help="where the result goes; - for stdout"
    )


def runner_repo_id(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--runner-repo-id",
        type=_repo_id,
        help="the runner repo's ID, so it's never removed; the workflow passes its own",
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


def engine_ref(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--engine-ref",
        type=lambda ref: ref or None,  # an action GitHub gives no ref ran as none
        help="a ref naming the code that runs, where its version alone doesn't, for the result",
    )
