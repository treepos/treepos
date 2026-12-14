"""A credential's keys, each read in order from the environment variable its place names, which
the workflow sets from the environment's secret on the one step that runs treepos. A variable
that isn't set, or is empty, as Actions leaves one whose secret is missing, is a `BootstrapError`,
never a key skipped: an unreadable input is never read as nothing."""

from collections.abc import Iterable, Iterator

from treepos.pipeline.errors import BootstrapError
from treepos.ports.secrets import Secrets
from treepos.ports.sign_in import Key


def keys(names: Iterable[str], secrets: Secrets) -> Iterator[Key]:
    """The key each of the variables `names` holds, read from `secrets` as it's reached."""
    for number, variable in enumerate(names, start=1):
        value = secrets.variable(variable)
        if not value:
            raise BootstrapError(f"key {number}'s variable {variable} isn't set, or is empty")
        yield Key(number, value, f"key {number}'s variable {variable}")
