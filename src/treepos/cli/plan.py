"""`treepos plan`: the tree from the runner file, planned against live state, written to `--out`.

Live state is read from GitHub, signed in with what `--credential` names, the runner object's
credential unless it names a raw token, or from the in-memory GitHub a `--live-state` file holds.
The runner repo, named by `--runner-repo-id`, is never removed.
Findings are logged, then the result is written, even with error findings, so they can be read,
with `changes` in `--github-output`: whether there's an operation to apply. A run that can't start
writes nothing, and says why.
"""

import argparse
import sys
from typing import Any

from treepos.cli import options
from treepos.cli.github_output import flag, write_outputs
from treepos.cli.log import log
from treepos.cli.out import OutError, write
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.live import LiveGitHub, LiveSource, LiveStateFile
from treepos.pipeline.plan.result import plan_result, stopped
from treepos.pipeline.plan.run import run_plan
from treepos.pipeline.services import Services


def add(commands: Any) -> None:  # argparse's subparsers action, which it doesn't export
    parser: argparse.ArgumentParser = commands.add_parser(
        "plan", help="plan the tree against live state, changing nothing"
    )
    options.runner(parser)
    options.credential(parser)
    options.live_state(parser)
    options.runner_repo_id(parser)
    options.run_id(parser)
    options.github_output(parser)
    options.engine_ref(parser)
    options.out(parser, "plan")
    parser.set_defaults(run=run)


def run(arguments: argparse.Namespace, services: Services) -> int:
    live: LiveSource = (
        LiveGitHub(arguments.credential)
        if arguments.live_state is None
        else LiveStateFile(arguments.live_state)
    )
    try:
        planned = run_plan(
            arguments.runner,
            live=live,
            runner_repo_id=arguments.runner_repo_id,
            run_id=arguments.run_id,
            services=services,
        )
    except BootstrapError as error:
        print(f"treepos plan: {error}", file=sys.stderr)
        return 2
    result = plan_result(planned, engine_ref=arguments.engine_ref)
    log(planned.findings)
    try:
        write(result, arguments.out)
        write_outputs(arguments.github_output, {"changes": flag(changes(result))})
    except OutError as error:
        print(f"treepos plan: {error}", file=sys.stderr)
        return 2
    if stopped(planned):
        return 2
    return 0 if result["ok"] else 1


def changes(result: dict[str, Any]) -> bool:
    """Whether the plan has an operation to apply: none for a plan that can't be applied."""
    return bool(result["applicable"]) and bool(result["operations"])
