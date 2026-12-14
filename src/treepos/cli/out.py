"""Writing a command's result as JSON, in UTF-8: to the `--out` file, or to stdout for `-`; and
adding text to a file the workflow reads, as `--github-output` and `--summary` name."""

import json
import sys
from pathlib import Path

from treepos.core.json import JSON


class OutError(Exception):
    """The result, or text for the workflow, couldn't be written where an option says."""


def write(result: JSON, out: str) -> None:
    data = (json.dumps(result, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    try:
        if out == "-":
            sys.stdout.flush()
            sys.stdout.buffer.write(data)  # UTF-8, whatever the console's encoding
            sys.stdout.buffer.flush()
        else:
            Path(out).write_bytes(data)
    except OSError as error:
        raise OutError(f"the result can't be written to {out}: {error}") from error


def append(path: Path, text: str, what: str) -> None:
    """`text` added to what `path` holds, in UTF-8 with Unix line ends; an `OutError` naming `what`
    if it can't be."""
    try:
        with path.open("a", encoding="utf-8", newline="\n") as file:
            file.write(text)
    except OSError as error:
        raise OutError(f"the {what} can't be written to {path}: {error}") from error
