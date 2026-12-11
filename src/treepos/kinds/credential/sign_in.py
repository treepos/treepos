"""A credential as a run signs in with it: what it signs in as, and the secret each of its keys
is read from, in order."""

from treepos.framework.built import Built
from treepos.kinds.credential.spec import CredentialSpec
from treepos.kinds.runner_secret.spec import RunnerSecretSpec
from treepos.ports.sign_in import Credential


def signs_in_as(credential: Built) -> tuple[Credential, tuple[str, ...]]:
    """What `credential` signs in as, and its keys' secrets."""
    spec: CredentialSpec = credential.placed.spec
    held: list[RunnerSecretSpec] = [
        child.built.placed.spec for child in credential.children if child.at.parts[0] == "keys"
    ]
    return spec.signs_in_as(), tuple(secret.job_secret() for secret in held)
