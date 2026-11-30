"""`treepos apply`: a plan applied, the result to `--out`: to the `--live-state` file it was made
from, or else to live GitHub, signed in with the runner object's credential, never a raw token.
A plan that can't be applied is refused, writing nothing: exit 2. Otherwise each operation's status
is the result; a write GitHub refused exits 1, and one skipped because its precondition changed
doesn't, since the next plan plans it again.
"""

import argparse
import sys
from pathlib import Path
from typing import Any

from treepos.cli import options
from treepos.cli.github_output import flag, write_outputs
from treepos.cli.log import log
from treepos.cli.out import OutError, write
from treepos.pipeline.apply.result import apply_result
from treepos.pipeline.apply.run import run_apply
from treepos.pipeline.credential import RUNNER
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.live import LiveGitHub, LiveSource, LiveStateFile
from treepos.pipeline.services import Services


def add(commands: Any) -> None:  # argparse's subparsers action, which it doesn't export
    parser: argparse.ArgumentParser = commands.add_parser(
        "apply", help="apply a plan, to the live-state file it was made from, or to GitHub"
    )
    parser.add_argument(
        "--plan", type=Path, default=Path(options.result_file("plan")), help="the plan to apply"
    )
    options.runner(parser)
    options.live_state(parser)
    options.github_output(parser)
    options.engine_ref(parser)
    options.out(parser, "apply")
    parser.set_defaults(run=run)


def run(arguments: argparse.Namespace, services: Services) -> int:
    live: LiveSource = (
        LiveGitHub(RUNNER) if arguments.live_state is None else LiveStateFile(arguments.live_state)
    )
    try:
        applied = run_apply(arguments.plan, runner=arguments.runner, live=live, services=services)
    except BootstrapError as error:
        print(f"treepos apply: {error}", file=sys.stderr)
        return 2
    result = apply_result(applied, engine_ref=arguments.engine_ref)
    log(applied.findings)
    try:
        write(result, arguments.out)
        write_outputs(arguments.github_output, {"complete": flag(bool(result["complete"]))})
    except OutError as error:
        print(f"treepos apply: {error}", file=sys.stderr)
        return 2
    return 0 if result["ok"] else 1
