"""The host's secrets: its environment, standard input, files and gh's login."""

import os
import subprocess
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, TextIO

from treepos.ports.secrets import SecretUnreadable

type Run = Callable[..., subprocess.CompletedProcess[str]]


@dataclass(frozen=True, repr=False)  # a repr would print the environment, and every secret in it
class HostSecrets:
    """The host's secrets, read from `environ`, `stdin` and what `run` runs, each of which may be
    given in the host's place."""

    environ: Mapping[str, str] = field(default_factory=lambda: os.environ)
    stdin: TextIO = field(default_factory=lambda: sys.stdin)
    run: Run = subprocess.run

    def __repr__(self) -> str:
        return "HostSecrets()"

    def variable(self, name: str) -> str | None:
        return self.environ.get(name)

    def file(self, path: Path, *, where: str) -> str:
        return _file(path, where)

    def standard_input(self) -> str:
        return self.stdin.read()

    def gh_token(self) -> str:
        return _gh(self.run)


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
