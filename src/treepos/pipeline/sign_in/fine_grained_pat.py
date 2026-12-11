"""Signing in with a fine-grained PAT: the first of its keys that authenticates, as its account.

The next key is tried only after GitHub refuses one as unauthenticated, never after any other
failure, such as a 403 or a 404, which another key wouldn't mend. Each key must sign in as the
declared account before it's used; one that signs in as anyone else stops the run.
"""

from collections.abc import Callable, Mapping
from typing import Any

from githubkit import GitHub

from treepos.adapters.github_api.api.errors import UNAUTHENTICATED, ApiError
from treepos.adapters.github_api.githubkit_api.clients import client
from treepos.adapters.github_api.githubkit_api.session import SessionClient
from treepos.adapters.github_api.githubkit_api.transport import Transport
from treepos.framework.built import Built
from treepos.github.values.login import same_login
from treepos.kinds.credential.fine_grained_pat.spec import FineGrainedPatSpec
from treepos.pipeline.credential import token
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.sign_in.keys import keys
from treepos.pipeline.sign_in.signed_in import SignedIn


def sign_in(
    credential: Built,
    environ: Mapping[str, str],
    *,
    connect: Callable[[str], GitHub[Any]] = client,
) -> SignedIn:
    spec: FineGrainedPatSpec = credential.placed.spec
    for number, text, where in keys(credential, environ):
        transport = Transport(connect(token(text, where)))
        try:
            account = SessionClient(transport).identity()
        except ApiError as error:
            if error.status == UNAUTHENTICATED:
                continue
            raise BootstrapError(f"key {number} can't sign in: {error}") from error
        if not same_login(account.login, spec.account):
            raise BootstrapError(
                f"key {number} signs in as {account.login}, not the credential's account,"
                f" {spec.account}"
            )
        return SignedIn(transport, account)
    raise BootstrapError(f"no key of the credential signs in as {spec.account}")
