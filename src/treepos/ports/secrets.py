"""Where a run reads what it signs in with: the job's secrets, and the places a raw token's form
names. What's read is never quoted, in a message or anywhere else."""

from pathlib import Path
from typing import Protocol


class SecretUnreadable(Exception):
    """Why a secret can't be read, never quoting it."""


class Secrets(Protocol):
    def secret(self, name: str) -> str | None:
        """The job's secret `name`, or none if the job has no such secret."""
        ...

    def variable(self, name: str) -> str | None:
        """The environment variable `name`, or none if it's unset."""
        ...

    def file(self, path: Path, *, repo: Path, where: str) -> str:
        """The text of the file at `path`, which must be outside the repo's working copy `repo`,
        where it could be committed, and its owner's alone; `where` names it in a message, which
        never quotes the path."""
        ...

    def standard_input(self) -> str:
        """All of standard input."""
        ...

    def gh_token(self) -> str:
        """The token `gh auth token` gives, from gh's login."""
        ...
