"""A command's outputs for the workflow, written to the file `--github-output` names, as Actions
reads its step outputs: one `name=value` line each, added to what's there. Nothing reads
`$GITHUB_OUTPUT` on its own: the workflow passes it."""

from collections.abc import Mapping
from pathlib import Path

from treepos.cli.out import append


def write_outputs(path: Path | None, outputs: Mapping[str, str]) -> None:
    if path is None:
        return
    append(path, "".join(f"{name}={value}\n" for name, value in outputs.items()), "outputs")


def flag(value: bool) -> str:
    """A yes or no as a workflow's `if:` compares it."""
    return "true" if value else "false"
