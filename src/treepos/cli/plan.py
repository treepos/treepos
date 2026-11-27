"""`treepos plan`: the tree from the runner file, planned against live state, written to `--out`.

Live GitHub isn't read yet, so `--live-state` is needed: the in-memory GitHub's starting state.
Findings are logged, then the result is written, even with error findings, so they can be
read. A run that can't start writes nothing, and says why.
"""

import argparse
import sys
from pathlib import Path
from typing import Any

from treepos.cli.log import log
from treepos.cli.out import OutError, write
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.plan.result import plan_result, stopped
from treepos.pipeline.plan.run import run_plan
from treepos.pipeline.plan.runner_repo import RUNNER_FILE


def add(commands: Any) -> None:  # argparse's subparsers action, which it doesn't export
    parser: argparse.ArgumentParser = commands.add_parser(
        "plan", help="plan the tree against live state, changing nothing"
    )
    parser.add_argument("--runner", type=Path, default=Path(RUNNER_FILE), help="the runner file")
    parser.add_argument(
        "--live-state",
        type=Path,
        help="a live-state file, read instead of live GitHub; required until live GitHub is read",
    )
    parser.add_argument(
        "--out", default="treepos-plan.json", help="where the result goes; - for stdout"
    )
    parser.set_defaults(run=run)


def run(arguments: argparse.Namespace) -> int:
    if arguments.live_state is None:
        print("treepos plan: live GitHub isn't read yet; pass --live-state <file>", file=sys.stderr)
        return 2
    try:
        planned = run_plan(arguments.runner, live_state=arguments.live_state)
    except BootstrapError as error:
        print(f"treepos plan: {error}", file=sys.stderr)
        return 2
    result = plan_result(planned)
    log(planned.findings)
    try:
        write(result, arguments.out)
    except OutError as error:
        print(f"treepos plan: {error}", file=sys.stderr)
        return 2
    if stopped(planned):
        return 2
    return 0 if result["ok"] else 1
