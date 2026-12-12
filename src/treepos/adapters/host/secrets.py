"""The host's secrets: its environment, standard input, files and gh's login.

In Actions, the workflow passes the job's secrets as one JSON object, `TREEPOS_SECRETS`, since it
can't know their names; a secret is read from it, or else from the environment variable of the
same name, as on a laptop. A `TREEPOS_SECRETS` that isn't an object of strings can't be read, never
read as no secrets: an unreadable input is never read as nothing. What's wrong with it is never
quoted, since it holds secrets.
"""

import json
import os
import subprocess
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, TextIO, cast

from treepos.ports.secrets import SecretUnreadable

SECRETS = "TREEPOS_SECRETS"  # the job's secrets, as the workflow passes them

type Run = Callable[..., subprocess.CompletedProcess[str]]


@dataclass(frozen=True, repr=False)  # a repr would print the environment, and every secret in it
class HostSecrets:
    """The host's secrets, read from `environ`, `stdin` and what `run` runs, which a test
    replaces."""

    environ: Mapping[str, str] = field(default_factory=lambda: os.environ)
    stdin: TextIO = field(default_factory=lambda: sys.stdin)
    run: Run = subprocess.run

    def __repr__(self) -> str:
        return "HostSecrets()"

    def secret(self, name: str) -> str | None:
        # TREEPOS_SECRETS is read again for each secret: a credential has few keys.
        return _handed(self.environ).get(name, self.environ.get(name))

    def variable(self, name: str) -> str | None:
        return self.environ.get(name)

    def file(self, path: Path, *, where: str) -> str:
        return _file(path, where)

    def standard_input(self) -> str:
        return self.stdin.read()

    def gh_token(self) -> str:
        return _gh(self.run)


def _handed(environ: Mapping[str, str]) -> Mapping[str, str]:
    """The secrets the workflow handed the job in `TREEPOS_SECRETS`, if it did."""
    if SECRETS not in environ:
        return {}
    try:
        handed: object = json.loads(environ[SECRETS])
    except json.JSONDecodeError:
        raise SecretUnreadable(f"{SECRETS} isn't JSON") from None  # its text would quote secrets
    if not isinstance(handed, dict) or not all(
        isinstance(value, str) for value in cast(dict[object, object], handed).values()
    ):
        raise SecretUnreadable(f"{SECRETS} isn't an object of secrets, each a string")
    return cast(dict[str, str], handed)


def _file(path: Path, where: str) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError as error:
        raise SecretUnreadable(f"{where} can't be read: {error.strerror}") from None
    except UnicodeDecodeError:
        raise SecretUnreadable(f"{where} isn't UTF-8 text") from None


def _gh(run: Run) -> str:
    try:
        done: subprocess.CompletedProcess[Any] = run(
            ["gh", "auth", "token"], capture_output=True, text=True, check=False
        )
    except OSError as error:
        raise SecretUnreadable(f"gh auth token couldn't run: {error.strerror}") from None
    if done.returncode != 0:
        raise SecretUnreadable(f"gh auth token failed: {str(done.stderr).strip()}")
    return str(done.stdout)
