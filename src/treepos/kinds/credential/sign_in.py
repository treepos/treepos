"""A credential as a run signs in with it: what it signs in as, and the secret each of its keys
is read from, in order. Only an environment secret is read yet, which a key's other secret stops
the run at, once that key is reached."""

from collections.abc import Iterator

from treepos.framework.built import Built
from treepos.kinds.credential.app_installation.spec import AppInstallationSpec
from treepos.kinds.credential.fine_grained_pat.spec import FineGrainedPatSpec
from treepos.kinds.runner_secret.environment_secret.spec import EnvironmentSecretSpec
from treepos.ports.sign_in import AppInstallation, Credential, FineGrainedPat, SignInError


def signs_in_as(credential: Built) -> tuple[Credential, Iterator[str]]:
    """What `credential` signs in as, and its keys' secrets; a `SignInError` if it can't yet."""
    spec = credential.placed.spec
    if isinstance(spec, FineGrainedPatSpec):
        return FineGrainedPat(spec.account), _secrets(credential)
    if isinstance(spec, AppInstallationSpec):
        return AppInstallation(spec.app_id, spec.installation_id), _secrets(credential)
    kind = credential.placed.definition.name
    raise SignInError(f"the runner's credential is a {kind}, which can't sign in yet")


def _secrets(credential: Built) -> Iterator[str]:
    held = [child.built for child in credential.children if child.at.parts[0] == "keys"]
    for number, secret in enumerate(held, start=1):
        spec = secret.placed.spec
        if not isinstance(spec, EnvironmentSecretSpec):
            kind = secret.placed.definition.name
            raise SignInError(f"key {number} is read from a {kind}, which isn't read yet")
        yield spec.secret
