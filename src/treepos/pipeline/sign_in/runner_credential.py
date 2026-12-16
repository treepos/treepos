"""The runner's credential, as the run's settings give it, signed in with the first of its keys
that authenticates. The next key is tried only after GitHub refuses one as unauthenticated, never
after any other failure, which another key wouldn't mend, so a run signs in as one account. Each
key is read only once it's reached."""

from treepos.adapters.github_api import opened
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.sign_in.credential import RunnerCredential
from treepos.pipeline.sign_in.keys import keys
from treepos.ports.secrets import Secrets
from treepos.ports.sign_in import Key, SignInError, Unauthenticated


def signed_in(credential: RunnerCredential, secrets: Secrets) -> tuple[opened.GitHub, Key]:
    """GitHub signed in to with `credential`, its keys read from `secrets`, and the key that
    signed in."""
    sign_in = opened.signing_in(credential.signs_in_as)
    try:
        for key in keys(credential.keys, secrets):
            try:
                return sign_in(key), key
            except Unauthenticated:
                continue
    except SignInError as error:
        raise BootstrapError(str(error)) from error
    raise BootstrapError("no key of the credential signs in")
