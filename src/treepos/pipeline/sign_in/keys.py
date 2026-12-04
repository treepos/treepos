"""A credential's keys, each read from the runner secret it names, in order.

An environment secret is the one Actions hands the job running in the credential's environment.
The workflow passes the job's secrets as one JSON object, `TREEPOS_SECRETS`, since it can't know
their names; a secret is read from it, or else from the environment variable of the same name, as
on a laptop. A secret that isn't set, or a `TREEPOS_SECRETS` that isn't an object of strings, is a
`BootstrapError`, never a key skipped: an unreadable input is never read as nothing. What's wrong
with it is never quoted, since it holds secrets.
"""

import json
from collections.abc import Iterator, Mapping
from typing import cast

from treepos.framework.built import Built
from treepos.kinds.runner_secret.environment_secret.spec_0_1 import EnvironmentSecretSpec0_1
from treepos.pipeline.errors import BootstrapError

SECRETS = "TREEPOS_SECRETS"  # the job's secrets, as the workflow passes them


def keys(credential: Built, environ: Mapping[str, str]) -> Iterator[tuple[int, str, str]]:
    """Each key's place in `keys`, from 1, its secret's text, and where it was read, which never
    names it."""
    handed = _handed(environ)
    secrets = [child.built for child in credential.children if child.at.parts[0] == "keys"]
    for number, secret in enumerate(secrets, start=1):
        spec = secret.placed.spec
        if not isinstance(spec, EnvironmentSecretSpec0_1):
            kind = secret.placed.definition.name
            raise BootstrapError(f"key {number} is read from a {kind}, which isn't read yet")
        value = handed.get(spec.secret, environ.get(spec.secret))
        if value is None:
            raise BootstrapError(f"key {number}'s secret {spec.secret} isn't set in the job")
        yield number, value, f"key {number}'s secret {spec.secret}"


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
