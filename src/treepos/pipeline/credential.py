"""A credential's token, read once at bootstrap from where its form says, never what it is.

A value on the command line would end up in shell history, process listings and CI logs, so a
form only says where the token is: `env:<VAR>`, `file:<path>`, `stdin` or `gh`. Each is a raw
token, which can only read, and makes a result a preview. A file inside the repo's working copy
is refused, as is one others may read or write (`adapters/host/secrets.py`). `RUNNER` names the
runner object's own credential, which signs in as its kind says.

Nothing here ever repeats what `--credential` was given, or what a token holds: either could be a
token pasted in the wrong place. A malformed token is refused before any HTTP library can quote it
in an error (`adapters/github_api/sign_in/token.py`).
"""

from pathlib import Path

from treepos.adapters.github_api.sign_in.token import token as checked
from treepos.pipeline.errors import BootstrapError
from treepos.ports.secrets import Secrets, SecretUnreadable
from treepos.ports.sign_in import SignInError

FORMS = "env:<VAR>, file:<path>, stdin or gh"
RUNNER = "runner"  # the form naming the runner object's own credential


def read_token(form: str, *, repo: Path, secrets: Secrets) -> str:
    """The token `form` names, read from `secrets`; `repo` is the runner file's folder, which a
    file may not be in."""
    try:
        return _read(form, repo, secrets)
    except SecretUnreadable as error:
        raise BootstrapError(str(error)) from None


def _read(form: str, repo: Path, secrets: Secrets) -> str:
    if form.startswith("env:") and form != "env:":
        where = "the environment variable --credential names"
        return token(secrets.variable(form[4:]) or "", where)
    if form.startswith("file:") and form != "file:":
        where = "the token file --credential names"
        text = secrets.file(Path(form[5:]), repo=repo, where=where)
        return token(text, "the file --credential names")
    if form == "stdin":
        return token(secrets.standard_input(), "standard input")
    if form == "gh":
        return token(secrets.gh_token(), "gh auth token")
    raise BootstrapError(
        f"a credential is one of these forms, which say where its token is: {FORMS}"
    )


def token(text: str, where: str) -> str:
    """The token `text` holds, checked to be one, read from `where`, which never names it."""
    try:
        return checked(text, where)
    except SignInError as error:
        raise BootstrapError(str(error)) from None
