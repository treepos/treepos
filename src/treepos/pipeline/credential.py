"""A credential's token, read once at bootstrap from where its form says, never what it is.

A value on the command line would end up in shell history, process listings and CI logs, so a
form only says where the token is: `env:<VAR>`, `file:<path>`, `stdin` or `gh`. Each is a raw
token, which can only read, and makes a result a preview. A file inside the repo's working copy
is refused, and on POSIX so is one anyone but its owner may read or write; Windows files carry no
such bits, so there it's the folder's permissions that keep it private. `RUNNER` names the runner
object's own credential, which signs in as its kind says.

Nothing here ever repeats what `--credential` was given, or what a token holds: either could be a
token pasted in the wrong place. A token must be one line of printable characters with no spaces,
so a malformed one is refused here, before any HTTP library can quote it in an error.
"""

import os
import stat
import subprocess
import sys
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any, TextIO

from treepos.pipeline.errors import BootstrapError

FORMS = "env:<VAR>, file:<path>, stdin or gh"
RUNNER = "runner"  # the form naming the runner object's own credential

type Run = Callable[..., subprocess.CompletedProcess[str]]


def read_token(
    form: str,
    *,
    repo: Path,
    environ: Mapping[str, str] = os.environ,
    stdin: TextIO = sys.stdin,
    run: Run = subprocess.run,
) -> str:
    """The token `form` names; `repo` is the runner repo's folder, which a file may not be in."""
    if form.startswith("env:") and form != "env:":
        return token(environ.get(form[4:], ""), "the environment variable --credential names")
    if form.startswith("file:") and form != "file:":
        return token(_file(Path(form[5:]), repo), "the file --credential names")
    if form == "stdin":
        return token(stdin.read(), "standard input")
    if form == "gh":
        return token(_gh(run), "gh auth token")
    raise BootstrapError(
        f"a credential is one of these forms, which say where its token is: {FORMS}"
    )


def token(text: str, where: str) -> str:
    """The token `text` holds, checked to be one, read from `where`, which never names it."""
    token = text.strip()
    if not token:
        raise BootstrapError(f"{where} holds no token")
    if not all(c.isprintable() and not c.isspace() for c in token):
        raise BootstrapError(f"{where} holds no token: a token is one line, with no spaces")
    return token


def _file(path: Path, repo: Path) -> str:
    where = "the token file --credential names"
    try:
        resolved = path.resolve(strict=True)
    except OSError as error:
        raise BootstrapError(f"{where} can't be read: {error.strerror}") from None
    if resolved.is_relative_to(repo.resolve()):
        raise BootstrapError(
            f"{where} is inside the repo's working copy, where it could be committed or "
            "rendered: keep it outside"
        )
    if os.name != "nt" and resolved.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise BootstrapError(f"others may read or write {where}: make it yours alone (600)")
    try:
        return resolved.read_text(encoding="utf-8")
    except OSError as error:
        raise BootstrapError(f"{where} can't be read: {error.strerror}") from None
    except UnicodeDecodeError:
        raise BootstrapError(f"{where} isn't UTF-8 text") from None


def _gh(run: Run) -> str:
    try:
        done: subprocess.CompletedProcess[Any] = run(
            ["gh", "auth", "token"], capture_output=True, text=True, check=False
        )
    except OSError as error:
        raise BootstrapError(f"gh auth token couldn't run: {error.strerror}") from None
    if done.returncode != 0:
        raise BootstrapError(f"gh auth token failed: {str(done.stderr).strip()}")
    return str(done.stdout)
