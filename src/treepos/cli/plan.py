"""`treepos plan`: the tree from the runner file, planned against live state, written to `--out`.

Live state is read from GitHub, signed in with what `--credential` names, the runner object's
credential unless it names a raw token, or from the in-memory GitHub a `--live-state` file holds.
The runner repo is named to GitHub by `--runner-repo-id` or `--runner-repo`; a live-state file
names its own.
Findings are logged, then the result is written, even with error findings, so they can be read. A
run that can't start writes nothing, and says why.
"""

import argparse
import sys
from typing import Any

from treepos.cli import options
from treepos.cli.log import log
from treepos.cli.out import OutError, write
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.live import LiveGitHub, LiveSource, LiveStateFile
from treepos.pipeline.plan.result import plan_result, stopped
from treepos.pipeline.plan.run import run_plan


def add(commands: Any) -> None:  # argparse's subparsers action, which it doesn't export
    parser: argparse.ArgumentParser = commands.add_parser(
        "plan", help="plan the tree against live state, changing nothing"
    )
    options.runner(parser)
    options.credential(parser)
    options.live_state(parser)
    options.runner_repo_ref(parser)
    options.out(parser, "plan")
    parser.set_defaults(run=run)


def run(arguments: argparse.Namespace) -> int:
    live: LiveSource = (
        LiveGitHub(arguments.credential)
        if arguments.live_state is None
        else LiveStateFile(arguments.live_state)
    )
    try:
        named = options.runner_repo_of(arguments)
        planned = run_plan(arguments.runner, live=live, runner_repo_ref=named)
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
