"""A credential's keys, each read in order from the job's secret it names, which Actions hands the
job running in the credential's environment. A secret that isn't set, or can't be read, is a
`BootstrapError`, never a key skipped: an unreadable input is never read as nothing."""

from collections.abc import Iterable, Iterator

from treepos.pipeline.errors import BootstrapError
from treepos.ports.secrets import Secrets, SecretUnreadable
from treepos.ports.sign_in import Key


def keys(names: Iterable[str], secrets: Secrets) -> Iterator[Key]:
    """The key each of the secrets `names` names holds, read from `secrets` as it's reached."""
    for number, secret in enumerate(names, start=1):
        try:
            value = secrets.secret(secret)
        except SecretUnreadable as error:
            raise BootstrapError(str(error)) from None
        if value is None:
            raise BootstrapError(f"key {number}'s secret {secret} isn't set in the job")
        yield Key(number, value, f"key {number}'s secret {secret}")
