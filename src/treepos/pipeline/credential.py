"""A raw token, read once at bootstrap from where it is, never what it is.

A token given as a value would end up in shell history, process listings and CI logs, so a raw
token is only ever named by where it is: an environment variable, a file, standard input or gh's
login. A raw token can only read, and makes a result a preview; without one, a run signs in with
the runner object's own credential, as its kind says.

Nothing here ever repeats where a raw token is, or what it holds: either could be a token pasted in
the wrong place. The GitHub adapter checks what's read is a token, before any HTTP library can
quote it in an error.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import NamedTuple

from treepos.pipeline.errors import BootstrapError
from treepos.ports.secrets import Secrets, SecretUnreadable


@dataclass(frozen=True)
class TokenVariable:
    """A raw token in the environment variable `name`."""

    name: str = field(repr=False)


@dataclass(frozen=True)
class TokenFile:
    """A raw token in the file at `path`."""

    path: Path = field(repr=False)


@dataclass(frozen=True)
class TokenStdin:
    """A raw token on standard input."""


@dataclass(frozen=True)
class TokenGh:
    """The raw token `gh auth token` gives, from gh's login."""


type RawToken = TokenVariable | TokenFile | TokenStdin | TokenGh


class TokenText(NamedTuple):
    """The text that holds a raw token, and where it was read, which never names it."""

    text: str
    where: str


def read_token(raw: RawToken, *, secrets: Secrets) -> TokenText:
    """The text that holds the raw token `raw`, read from `secrets`."""
    try:
        return _read(raw, secrets)
    except SecretUnreadable as error:
        raise BootstrapError(str(error)) from None


def _read(raw: RawToken, secrets: Secrets) -> TokenText:
    match raw:
        case TokenVariable(name=name):
            return TokenText(secrets.variable(name) or "", "the raw token's environment variable")
        case TokenFile(path=path):
            where = "the raw token's file"
            return TokenText(secrets.file(path, where=where), where)
        case TokenStdin():
            return TokenText(secrets.standard_input(), "standard input")
        case TokenGh():
            return TokenText(secrets.gh_token(), "gh auth token")
