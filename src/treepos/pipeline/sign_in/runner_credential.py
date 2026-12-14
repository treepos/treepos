"""The runner's credential, as the run's settings give it, signed in with."""

from treepos.adapters.github_api import opened
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.sign_in.credential import RunnerCredential
from treepos.pipeline.sign_in.keys import keys
from treepos.ports.secrets import Secrets
from treepos.ports.sign_in import SignInError


def signed_in(credential: RunnerCredential, secrets: Secrets) -> opened.GitHub:
    """GitHub signed in to with `credential`, its keys read from `secrets`."""
    try:
        return opened.signed_in(credential.signs_in_as, keys(credential.keys, secrets))
    except SignInError as error:
        raise BootstrapError(str(error)) from error
