"""What keeps a command from starting: the runner file, or live state, can't be read."""

from enum import Enum


class Instead(Enum):
    """What a run that can't start could do instead, which the command line says how to ask
    for."""

    RAW_TOKEN = "read with a raw token"
    LIVE_STATE_FILE = "apply to the live-state file"


class BootstrapError(Exception):
    """The run can't start, so nothing is planned or written; the CLI exits 2. `instead` is what
    it could do instead, if anything."""

    def __init__(self, message: str, *, instead: Instead | None = None) -> None:
        super().__init__(message)
        self.instead = instead
