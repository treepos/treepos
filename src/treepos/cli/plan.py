"""`treepos plan`: the tree read from the top file, planned against live state, written to `--out`.

Live state is read from GitHub, signed in with what `--credential` names, the runner's credential
or a raw token, or from the in-memory GitHub a `--live-state` file holds. The tree is named by
`--tree-id`, and the runner repo, named by `--runner-repo-id`, is never removed.
Findings are logged, then the result is written, even with error findings, so they can be read,
then its summary to `--summary`, then `changes` to `--github-output`: whether there's an operation
to apply. If the summary can't be written, `changes` isn't, so nothing is applied. A run that
can't start writes nothing, and says why.
"""

import argparse
import sys
from typing import Any

from treepos.cli import options
from treepos.cli.github_output import flag, write_outputs
from treepos.cli.log import log
from treepos.cli.out import OutError, append, write
from treepos.cli.summary import plan_summary
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.plan.result import plan_result
from treepos.pipeline.plan.run import run_plan
from treepos.pipeline.services import Services


def add(commands: Any) -> None:  # argparse's subparsers action, which it doesn't export
    parser: argparse.ArgumentParser = commands.add_parser(
        "plan", help="plan the tree against live state, changing nothing"
    )
    options.top(parser)
    options.settings(parser, options.TREE_ID)
    options.credential(parser)
    options.live_state(parser)
    options.runner_repo_id(parser)
    options.run_id(parser)
    options.github_output(parser)
    options.summary(parser)
    options.out(parser, "plan")
    parser.set_defaults(run=run)


def run(arguments: argparse.Namespace, services: Services) -> int:
    try:
        planned = run_plan(
            arguments.top,
            tree_id=arguments.tree_id,
            live=options.live_source(arguments),
            runner_repo_id=arguments.runner_repo_id,
            run_id=arguments.run_id,
            services=services,
        )
    except (BootstrapError, options.SettingError) as error:
        print(f"treepos plan: {error}", file=sys.stderr)
        return 2
    result = plan_result(planned)
    log(result)
    try:
        write(result, arguments.out)
        if arguments.summary is not None:
            append(arguments.summary, plan_summary(result), "summary")
        write_outputs(arguments.github_output, {"changes": flag(changes(result))})
    except OutError as error:
        print(f"treepos plan: {error}", file=sys.stderr)
        return 2
    return 0 if result["ok"] else 1


def changes(result: dict[str, Any]) -> bool:
    """Whether the plan has an operation to apply: none for a plan that can't be applied."""
    return bool(result["applicable"]) and bool(result["operations"])
