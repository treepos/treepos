"""Signing in with a fine-grained PAT: the first of its keys that authenticates, as its account.

The next key is tried only after GitHub refuses one as unauthenticated, never after any other
failure, such as a 403 or a 404, which another key wouldn't mend. Each key must sign in as the
declared account before it's used; one that signs in as anyone else stops the run.
"""

from collections.abc import Callable, Iterable
from typing import Any

from githubkit import GitHub

from treepos.adapters.github_api.api.errors import UNAUTHENTICATED, ApiError
from treepos.adapters.github_api.githubkit_api.clients import client
from treepos.adapters.github_api.githubkit_api.session import SessionClient
from treepos.adapters.github_api.githubkit_api.transport import Transport
from treepos.adapters.github_api.sign_in.signed_in import SignedIn
from treepos.adapters.github_api.sign_in.token import token
from treepos.github.values.login import same_login
from treepos.ports.sign_in import FineGrainedPat, Key, SignInError


def sign_in(
    credential: FineGrainedPat,
    keys: Iterable[Key],
    *,
    connect: Callable[[str], GitHub[Any]] = client,
) -> SignedIn:
    for key in keys:
        transport = Transport(connect(token(key.text, key.where)))
        try:
            account = SessionClient(transport).identity()
        except ApiError as error:
            if error.status == UNAUTHENTICATED:
                continue
            raise SignInError(f"key {key.number} can't sign in: {error}") from error
        if not same_login(account.login, credential.account):
            raise SignInError(
                f"key {key.number} signs in as {account.login}, not the credential's account,"
                f" {credential.account}"
            )
        return SignedIn(transport, account)
    raise SignInError(f"no key of the credential signs in as {credential.account}")
