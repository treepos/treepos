"""A credential's keys, each read from the runner secret it names, in order.

An environment secret is the job's environment variable of the same name, as the workflow hands
it in. A secret that isn't set is a `BootstrapError`, never a key skipped: an unreadable input is
never read as nothing.
"""

from collections.abc import Iterator, Mapping

from treepos.framework.built import Built
from treepos.kinds.runner_secret.environment_secret.spec import EnvironmentSecretSpec
from treepos.pipeline.errors import BootstrapError


def keys(credential: Built, environ: Mapping[str, str]) -> Iterator[tuple[int, str, str]]:
    """Each key's place in `keys`, from 1, its secret's text, and where it was read, which never
    names it."""
    secrets = [child.built for child in credential.children if child.at.parts[0] == "keys"]
    for number, secret in enumerate(secrets, start=1):
        spec = secret.placed.spec
        if not isinstance(spec, EnvironmentSecretSpec):
            kind = secret.placed.definition.name
            raise BootstrapError(f"key {number} is read from a {kind}, which isn't read yet")
        if spec.secret not in environ:
            raise BootstrapError(f"key {number}'s secret {spec.secret} isn't set in the job")
        yield number, environ[spec.secret], f"key {number}'s secret {spec.secret}"
