"""The runner object's credential, signed in with as its kind says.

A runner that declares none, or whose credential or top org couldn't be read, can't be signed in
with: the run stops, saying so, since there's nothing else it may sign in as. An App signs in for
the top org.
"""

from treepos.adapters.github_api.retrying import Retrying
from treepos.adapters.github_api.sign_in.credential import sign_in
from treepos.adapters.github_api.sign_in.signed_in import SignedIn
from treepos.framework.built import Built
from treepos.kinds.credential.sign_in import signs_in_as
from treepos.kinds.organization.login import login
from treepos.kinds.runner import held
from treepos.pipeline import credential
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.sign_in.keys import keys
from treepos.ports.secrets import Secrets
from treepos.ports.sign_in import SignInError


def signed_in(
    runner: Built | None, secrets: Secrets, *, retrying: Retrying | None = None
) -> SignedIn:
    """`runner`'s credential signed in with, its keys read from `secrets`."""
    declared = None if runner is None else held.credential(runner)
    top = None if runner is None else held.top(runner)
    if declared is None:
        raise BootstrapError(
            "the runner object declares no credential that could be read: declare one, or pass"
            f" a raw token's form, {credential.FORMS}"
        )
    if top is None:
        raise BootstrapError(
            "the runner's top org couldn't be read, so there's no org to sign in to"
        )
    try:
        signs_in, names = signs_in_as(declared)
        return sign_in(signs_in, login(top), keys(names, secrets), retrying or Retrying())
    except SignInError as error:
        raise BootstrapError(str(error)) from error
