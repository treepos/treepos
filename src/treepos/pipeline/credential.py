"""What a run signs in with, as its settings give it: the runner's credential, or a raw token,
each read once at bootstrap from where it is, never what it is.

A key or a token given as a value would end up in shell history, process listings and CI logs, so
each is only ever named by where it is. The runner's credential is what it signs in as, a machine
account's fine-grained tokens or an App's installation, and the environment variable each of its
keys is read from, tried in order. A raw token is in an environment variable, a file, standard input
or gh's login; it can only read, and makes a result a preview.

Nothing here ever repeats where a raw token is, or what it holds: either could be a token pasted in
the wrong place. The GitHub adapter checks what's read is a token, before any HTTP library can
quote it in an error.
"""

from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import NamedTuple

from treepos.github.values.login import login
from treepos.github.values.secret_name import secret_name
from treepos.pipeline.errors import BootstrapError
from treepos.ports.secrets import Secrets, SecretUnreadable
from treepos.ports.sign_in import AppInstallation, Credential, FineGrainedPat


@dataclass(frozen=True)
class RunnerCredential:
    """The runner's credential: what it signs in as, and the environment variable each of its keys
    is read from, in order."""

    signs_in_as: Credential
    keys: tuple[str, ...]


def fine_grained_pat(account: str, keys: Iterable[str]) -> RunnerCredential:
    """The machine account `account`'s fine-grained tokens, read from `keys`; a `ValueError` if
    `account` isn't a login."""
    return RunnerCredential(FineGrainedPat(login(account)), tuple(keys))


def app_installation(
    app_id: int, installation_id: int | None, keys: Iterable[str]
) -> RunnerCredential:
    """App `app_id`'s installation, `installation_id` or the one found for the org, its private
    keys read from `keys`."""
    return RunnerCredential(AppInstallation(app_id, installation_id), tuple(keys))


KEY_PLACE = "env:<VAR>"  # the one form a key's place takes


def key_variable(place: str) -> str:
    """The environment variable a key is read from, as its place, `env:<VAR>`, names it; a
    `ValueError` if it names none, which never repeats `place`: it could be a key pasted in the
    wrong place."""
    if not place.startswith("env:") or place == "env:":
        raise ValueError(f"a key's place is {KEY_PLACE}, the variable holding it, never the key")
    name = place.removeprefix("env:")
    try:
        return secret_name(name)
    except ValueError:
        raise ValueError(
            "a key's variable starts with GITHUB_, as only GitHub's own values do: name one"
            " holding the key"
        ) from None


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
