"""`treepos apply`: a plan applied, the result to `--out`: to the `--live-state` file it was made
from, or else to live GitHub, signed in with the runner's credential, which `--credential` and the
options beside it give, never a raw token, to the org the plan names, reading nothing of the tree.
GitHub is first verified to be in the state the plan was made from, unless `--no-verify` says to
write as planned. A plan that can't be applied is refused, writing nothing: exit 2. Otherwise each
operation's status is the result, with its summary to `--summary`; a write GitHub refused exits 1,
and one skipped because its precondition changed doesn't, since the next plan plans it again.
"""

import argparse
import sys
from pathlib import Path
from typing import Any

from treepos.cli import options
from treepos.cli.log import log
from treepos.cli.out import OutError, append, write
from treepos.cli.summary import apply_summary
from treepos.pipeline.apply.result import apply_result
from treepos.pipeline.apply.run import run_apply
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.services import Services


def add(commands: Any) -> None:  # argparse's subparsers action, which it doesn't export
    parser: argparse.ArgumentParser = commands.add_parser(
        "apply", help="apply a plan, to the live-state file it was made from, or to GitHub"
    )
    parser.add_argument(
        "--plan", type=Path, default=Path(options.result_file("plan")), help="the plan to apply"
    )
    parser.add_argument(
        "--no-verify",
        action="store_false",
        dest="verifying",
        help="write each operation as planned, assuming GitHub hasn't changed since the plan:"
        " no read first, so a change made since is written over",
    )
    options.credential(parser)
    options.live_state(parser)
    options.summary(parser)
    options.out(parser, "apply")
    parser.set_defaults(run=run)


def run(arguments: argparse.Namespace, services: Services) -> int:
    try:
        applied = run_apply(
            arguments.plan,
            to=options.applied_to(arguments),
            services=services,
            verifying=arguments.verifying,
        )
    except (BootstrapError, options.SettingError) as error:
        print(f"treepos apply: {error}", file=sys.stderr)
        return 2
    result = apply_result(applied)
    log(result)
    try:
        write(result, arguments.out)
        if arguments.summary is not None:
            append(arguments.summary, apply_summary(result, applied.operations), "summary")
    except OutError as error:
        print(f"treepos apply: {error}", file=sys.stderr)
        return 2
    return 0 if result["ok"] else 1
