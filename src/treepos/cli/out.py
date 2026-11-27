"""Writing a command's result as JSON, in UTF-8: to the `--out` file, or to stdout for `-`."""

import json
import sys
from pathlib import Path

from treepos.core.json import JSON


class OutError(Exception):
    """The result couldn't be written where `--out` says."""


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
