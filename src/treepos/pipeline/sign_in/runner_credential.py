"""The runner's credential, as the run's settings give it, signed in with for the top org."""

from treepos.adapters.github_api import opened
from treepos.pipeline.credential import RunnerCredential
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.sign_in.keys import keys
from treepos.ports.secrets import Secrets
from treepos.ports.sign_in import SignInError


def signed_in(credential: RunnerCredential, org: str, secrets: Secrets) -> opened.GitHub:
    """GitHub signed in to with `credential`, for `org`, its keys read from `secrets`."""
    try:
        return opened.signed_in(credential.signs_in_as, org, keys(credential.keys, secrets))
    except SignInError as error:
        raise BootstrapError(str(error)) from error
