"""A credential's keys, each read in order from the environment secret it names, which Actions
hands the job running in the credential's environment.

The workflow passes the job's secrets as one JSON object, `TREEPOS_SECRETS`, since it can't know
their names; a secret is read from it, or else from the environment variable of the same name, as
on a laptop. A secret that isn't set, or a `TREEPOS_SECRETS` that isn't an object of strings, is a
`BootstrapError`, never a key skipped: an unreadable input is never read as nothing. What's wrong
with it is never quoted, since it holds secrets.
"""

import json
from collections.abc import Iterable, Iterator, Mapping
from typing import cast

from treepos.pipeline.errors import BootstrapError
from treepos.ports.sign_in import Key

SECRETS = "TREEPOS_SECRETS"  # the job's secrets, as the workflow passes them


def keys(secrets: Iterable[str], environ: Mapping[str, str]) -> Iterator[Key]:
    """The key each of `secrets` holds, read as it's reached."""
    handed = _handed(environ)
    for number, secret in enumerate(secrets, start=1):
        value = handed.get(secret, environ.get(secret))
        if value is None:
            raise BootstrapError(f"key {number}'s secret {secret} isn't set in the job")
        yield Key(number, value, f"key {number}'s secret {secret}")


def _handed(environ: Mapping[str, str]) -> Mapping[str, str]:
    """The secrets the workflow handed the job in `TREEPOS_SECRETS`, if it did."""
    if SECRETS not in environ:
        return {}
    try:
        handed: object = json.loads(environ[SECRETS])
    except json.JSONDecodeError:
        raise BootstrapError(f"{SECRETS} isn't JSON") from None  # its text would quote secrets
    if not isinstance(handed, dict) or not all(
        isinstance(value, str) for value in cast(dict[object, object], handed).values()
    ):
        raise BootstrapError(f"{SECRETS} isn't an object of secrets, each a string")
    return cast(dict[str, str], handed)
