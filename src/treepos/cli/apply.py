"""`treepos apply`: a plan applied, the result to `--out`: to the `--live-state` file it was made
from, or else to live GitHub, signed in with the runner's credential, which `--credential` and
the options beside it give, never a raw token. The org is the one the top file holds, and the
plan must be the tree's `--tree-id` names.
A plan that can't be applied is refused, writing nothing: exit 2. Otherwise each operation's status
is the result; a write GitHub refused exits 1, and one skipped because its precondition changed
doesn't, since the next plan plans it again.
"""

import argparse
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from treepos.cli import options
from treepos.cli.log import log
from treepos.cli.out import OutError, write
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
    options.top(parser)
    options.settings(parser, options.TREE_ID)
    options.credential(parser)
    options.live_state(parser)
    options.out(parser, "apply")
    parser.set_defaults(run=run)


def run(arguments: argparse.Namespace, services: Services, environ: Mapping[str, str]) -> int:
    try:
        applied = run_apply(
            arguments.plan,
            top=arguments.top,
            tree_id=arguments.tree_id,
            live=options.live_source(arguments, environ),
            services=services,
        )
    except (BootstrapError, options.SettingError) as error:
        print(f"treepos apply: {options.said(error)}", file=sys.stderr)
        return 2
    result = apply_result(applied)
    log(applied.findings)
    try:
        write(result, arguments.out)
    except OutError as error:
        print(f"treepos apply: {error}", file=sys.stderr)
        return 2
    return 0 if result["ok"] else 1
