"""The command line's entry: parse the command and its arguments, then run it.

Each command returns its exit code: `0` ran with no errors, `1` ran with errors, and `2`
couldn't run, a usage error included. Nothing prompts.
"""

import argparse
import os
import sys
from collections.abc import Mapping, Sequence
from importlib.metadata import version
from typing import NoReturn

from treepos.cli import apply, options, plan
from treepos.pipeline.services import REAL, Services


def main(
    argv: Sequence[str] | None = None,
    *,
    services: Services = REAL,
    environ: Mapping[str, str] | None = None,
) -> int:
    """The command `argv` names, run with `services`: the real ones, or a test's. The run's
    settings a flag doesn't give are read from `environ`, the process's environment unless a test
    gives its own; a credential's keys and a raw token are read through `services`."""
    parser = argparse.ArgumentParser(
        prog="treepos", description="Plan and apply a GitHub org from a tree."
    )
    parser.add_argument("--version", action="version", version=f"treepos {version('treepos')}")
    commands = parser.add_subparsers(dest="command", required=True, metavar="command")
    plan.add(commands)
    apply.add(commands)
    try:
        arguments = parser.parse_args(argv)
    except SystemExit as stop:  # argparse's usage errors and --help
        return stop.code if isinstance(stop.code, int) else 2
    variables = os.environ if environ is None else environ
    try:
        options.with_variables(arguments, variables)
    except options.SettingError as error:
        print(f"treepos {arguments.command}: {error}", file=sys.stderr)
        return 2
    return arguments.run(arguments, services, variables)


def run() -> NoReturn:
    """The `treepos` script."""
    sys.exit(main())
