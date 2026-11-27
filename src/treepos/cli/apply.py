"""`treepos apply`: a plan applied to the live-state file it was made from, the result to `--out`.

It applies with the runner object's credential, never a raw token, and that isn't read yet, so
for now it applies only to a `--live-state` file, the one the plan was made from. A plan that
can't be applied is refused, writing nothing: exit 2. Otherwise each operation's status is the
result; a write GitHub refused exits 1, and one skipped because its precondition changed doesn't,
since the next plan plans it again.
"""

import argparse
import sys
from pathlib import Path
from typing import Any

from treepos.cli import options
from treepos.cli.log import log
from treepos.cli.out import OutError, write
from treepos.pipeline.apply.result import apply_result
from treepos.pipeline.apply.run import run_apply
from treepos.pipeline.errors import BootstrapError


def add(commands: Any) -> None:  # argparse's subparsers action, which it doesn't export
    parser: argparse.ArgumentParser = commands.add_parser(
        "apply", help="apply a plan, here to the live-state file it was made from"
    )
    parser.add_argument(
        "--plan", type=Path, default=Path(options.result_file("plan")), help="the plan to apply"
    )
    options.runner(parser)
    options.live_state(parser)
    options.out(parser, "apply")
    parser.set_defaults(run=run)


def run(arguments: argparse.Namespace) -> int:
    if arguments.live_state is None:
        print(
            "treepos apply: it applies with the runner object's credential, which isn't read "
            "yet; pass --live-state <file>, the live-state file the plan was made from",
            file=sys.stderr,
        )
        return 2
    try:
        applied = run_apply(
            arguments.plan, runner=arguments.runner, live_state=arguments.live_state
        )
    except BootstrapError as error:
        print(f"treepos apply: {error}", file=sys.stderr)
        return 2
    result = apply_result(applied)
    log(applied.findings)
    try:
        write(result, arguments.out)
    except OutError as error:
        print(f"treepos apply: {error}", file=sys.stderr)
        return 2
    return 0 if result["ok"] else 1
