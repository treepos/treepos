"""A live-state file on disk: the in-memory GitHub it holds, read whole and written back whole.

A live-state file's snapshot is the SHA-256 of its bytes, so a plan made from the file can be
applied to it, and to no other. Its text is parsed and written by the functions a caller gives,
as no adapter imports another.
"""

import hashlib
from dataclasses import dataclass
from pathlib import Path

from treepos.adapters.memory_github.live_state import Emit, LiveStateError, Parse, dump, load
from treepos.adapters.memory_github.store import MemoryGitHub


@dataclass(frozen=True)
class LiveState:
    github: MemoryGitHub
    snapshot: str  # `sha256:` and the file's digest


def read(path: Path, *, parse: Parse) -> LiveState:
    """The in-memory GitHub the file at `path` holds, and the file's snapshot."""
    try:
        data = path.read_bytes()
        text = data.decode("utf-8")
    except FileNotFoundError as error:
        raise LiveStateError(f"there's no live state at {path}") from error
    except (OSError, UnicodeDecodeError) as error:
        raise LiveStateError(f"the live state {path} can't be read: {error}") from error
    github = load(text, file=str(path), parse=parse)
    return LiveState(github, f"sha256:{hashlib.sha256(data).hexdigest()}")


def write(github: MemoryGitHub, path: Path, *, emit: Emit) -> None:
    """`github`'s state written over the file at `path`, all at once: a write that fails leaves
    the file as it was."""
    partial = path.with_name(f".{path.name}.writing")
    try:
        partial.write_bytes(dump(github, emit=emit).encode("utf-8"))
        partial.replace(path)
    except OSError as error:
        partial.unlink(missing_ok=True)
        raise LiveStateError(f"the live state {path} can't be written: {error}") from error
