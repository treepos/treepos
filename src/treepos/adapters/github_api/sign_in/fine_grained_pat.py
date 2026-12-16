"""Signing in with one of a fine-grained PAT's keys, as the account it belongs to, which holding
the key is the authority to act as.

GitHub refusing the key as unauthenticated is an `Unauthenticated`, which another key may mend; any
other failure, such as a 403 or a 404, is a `SignInError`, which another key wouldn't.
"""

from collections.abc import Callable
from typing import Any

from githubkit import GitHub

from treepos.adapters.github_api.api.errors import UNAUTHENTICATED, ApiError
from treepos.adapters.github_api.githubkit_api.clients import client
from treepos.adapters.github_api.githubkit_api.session import SessionClient
from treepos.adapters.github_api.githubkit_api.transport import Transport
from treepos.adapters.github_api.sign_in.signed_in import SignedIn
from treepos.adapters.github_api.sign_in.token import token
from treepos.ports.sign_in import FineGrainedPat, Key, SignInError, Unauthenticated


def sign_in(
    credential: FineGrainedPat,
    key: Key,
    *,
    connect: Callable[[str], GitHub[Any]] = client,
) -> SignedIn:
    transport = Transport(connect(token(key.text, key.where)))
    try:
        account = SessionClient(transport).identity()
    except ApiError as error:
        if error.status == UNAUTHENTICATED:
            raise Unauthenticated(f"key {key.number} doesn't authenticate") from error
        raise SignInError(f"key {key.number} can't sign in: {error}") from error
    return SignedIn(transport, account)
