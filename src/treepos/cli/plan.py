"""`treepos plan`: the tree from the runner file, planned against live state, written to `--out`.

Live GitHub isn't read yet, so `--live-state` is needed: the in-memory GitHub's starting state.
Findings are logged, then the result is written, even with error findings, so they can be
read. A run that can't start writes nothing, and says why.
"""

import argparse
import sys
from typing import Any

from treepos.cli import options
from treepos.cli.log import log
from treepos.cli.out import OutError, write
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.plan.result import plan_result, stopped
from treepos.pipeline.plan.run import run_plan


def add(commands: Any) -> None:  # argparse's subparsers action, which it doesn't export
    parser: argparse.ArgumentParser = commands.add_parser(
        "plan", help="plan the tree against live state, changing nothing"
    )
    options.runner(parser)
    options.live_state(parser)
    options.out(parser, "plan")
    parser.set_defaults(run=run)


def run(arguments: argparse.Namespace) -> int:
    if arguments.live_state is None:
        print(options.no_live_state("plan"), file=sys.stderr)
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
