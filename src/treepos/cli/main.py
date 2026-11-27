"""The command line's entry: parse the command and its arguments, then run it.

Each command returns its exit code: `0` ran with no errors, `1` ran with errors, and `2`
couldn't run, a usage error included. Nothing prompts.
"""

import argparse
import sys
from collections.abc import Sequence
from typing import NoReturn

from treepos.cli import apply, plan


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="treepos", description="Plan and apply a GitHub org from a tree."
    )
    commands = parser.add_subparsers(dest="command", required=True, metavar="command")
    plan.add(commands)
    apply.add(commands)
    try:
        arguments = parser.parse_args(argv)
    except SystemExit as stop:  # argparse's usage errors and --help
        return stop.code if isinstance(stop.code, int) else 2
    return arguments.run(arguments)


def run() -> NoReturn:
    """The `treepos` script."""
    sys.exit(main())
