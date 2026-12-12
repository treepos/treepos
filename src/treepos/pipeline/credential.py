"""A credential's token, read once at bootstrap from where its form says, never what it is.

A value on the command line would end up in shell history, process listings and CI logs, so a
form only says where the token is: `env:<VAR>`, `file:<path>`, `stdin` or `gh`. Each is a raw
token, which can only read, and makes a result a preview. `RUNNER` names the runner object's own
credential, which signs in as its kind says.

Nothing here ever repeats what `--credential` was given, or what a token holds: either could be a
token pasted in the wrong place. The GitHub adapter checks what's read is a token, before any HTTP
library can quote it in an error.
"""

from pathlib import Path
from typing import NamedTuple

from treepos.pipeline.errors import BootstrapError
from treepos.ports.secrets import Secrets, SecretUnreadable

FORMS = "env:<VAR>, file:<path>, stdin or gh"
RUNNER = "runner"  # the form naming the runner object's own credential


class TokenText(NamedTuple):
    """The text that holds a raw token, and where it was read, which never names it."""

    text: str
    where: str


def read_token(form: str, *, secrets: Secrets) -> TokenText:
    """The text that holds the token `form` names, read from `secrets`."""
    try:
        return _read(form, secrets)
    except SecretUnreadable as error:
        raise BootstrapError(str(error)) from None


def _read(form: str, secrets: Secrets) -> TokenText:
    if form.startswith("env:") and form != "env:":
        return TokenText(
            secrets.variable(form[4:]) or "", "the environment variable --credential names"
        )
    if form.startswith("file:") and form != "file:":
        text = secrets.file(Path(form[5:]), where="the token file --credential names")
        return TokenText(text, "the file --credential names")
    if form == "stdin":
        return TokenText(secrets.standard_input(), "standard input")
    if form == "gh":
        return TokenText(secrets.gh_token(), "gh auth token")
    raise BootstrapError(
        f"a credential is one of these forms, which say where its token is: {FORMS}"
    )
