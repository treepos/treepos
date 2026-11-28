"""The options commands share, each defined once and meaning the same in every command."""

import argparse
from pathlib import Path

from treepos.pipeline.credential import FORMS, RUNNER
from treepos.pipeline.runner_repo import RUNNER_FILE
from treepos.pipeline.runner_repo_ref import RunnerRepoId, RunnerRepoName, RunnerRepoRef, parse_name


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


def runner_repo_ref(parser: argparse.ArgumentParser) -> None:
    named = parser.add_mutually_exclusive_group()
    named.add_argument(
        "--runner-repo-id",
        type=_repo_id,
        help="the runner repo's ID, as the action passes it from the workflow's context",
    )
    named.add_argument(
        "--runner-repo", type=_repo_name, help="the runner repo, owner/name, looked up once"
    )


def runner_repo_of(arguments: argparse.Namespace) -> RunnerRepoRef | None:
    """The runner repo the arguments name, if they name one."""
    if arguments.runner_repo_id is not None:
        return RunnerRepoId(arguments.runner_repo_id)
    named: RunnerRepoName | None = arguments.runner_repo
    return named


def _repo_id(text: str) -> int:
    if not text.isdigit() or int(text) < 1:
        raise argparse.ArgumentTypeError(f"{text!r} isn't a repo's ID")
    return int(text)


def _repo_name(text: str) -> RunnerRepoName:
    try:
        return parse_name(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from error
