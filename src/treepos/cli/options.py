"""The options commands share, each defined once and meaning the same in every command."""

import argparse
from pathlib import Path

from treepos.pipeline.credential import FORMS, RUNNER
from treepos.pipeline.runner_repo import RUNNER_FILE


def runner(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--runner", type=Path, default=Path(RUNNER_FILE), help="the runner file")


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
