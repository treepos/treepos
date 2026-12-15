"""Signing in with a fine-grained PAT: the first of its keys that authenticates, as the account
it belongs to, which holding the key is the authority to act as.

The next key is tried only after GitHub refuses one as unauthenticated, never after any other
failure, such as a 403 or a 404, which another key wouldn't mend, so a run signs in as one account.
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
        return SignedIn(transport, account, key)
    raise SignInError("no key of the credential signs in")
