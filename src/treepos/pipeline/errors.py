"""What keeps a command from starting: the top file, the run's settings, or live state, can't be
read."""

from enum import Enum


class Instead(Enum):
    """What a run that can't start could do instead, which the command line says how to ask
    for."""

    CREDENTIAL = "give a credential, or read a live-state file"
    RUNNER_CREDENTIAL = "give the runner's credential, or apply to the live-state file"


class BootstrapError(Exception):
    """The run can't start, so nothing is planned or written; the CLI exits 2. `instead` is what
    it could do instead, if anything."""

    def __init__(self, message: str, *, instead: Instead | None = None) -> None:
        super().__init__(message)
        self.instead = instead
