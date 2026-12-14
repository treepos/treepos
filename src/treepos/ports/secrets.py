"""Where a run reads what it signs in with: the environment variables its keys are in, and the
places a raw token may be. What's read is never quoted, in a message or anywhere else."""

from pathlib import Path
from typing import Protocol


class SecretUnreadable(Exception):
    """Why a secret can't be read, never quoting it."""


class Secrets(Protocol):
    def variable(self, name: str) -> str | None:
        """The environment variable `name`, or none if it's unset."""
        ...

    def file(self, path: Path, *, where: str) -> str:
        """The text of the file at `path`; `where` names it in a message, which never quotes the
        path."""
        ...

    def standard_input(self) -> str:
        """All of standard input."""
        ...

    def gh_token(self) -> str:
        """The token `gh auth token` gives, from gh's login."""
        ...
