"""Signing in as a GitHub App's installation, the one the credential names, with the first of its
keys that works.

Each key is one of the App's private keys, which signs the JWT its installation's token is taken
with; the next is tried only after GitHub refuses one as unauthenticated, never after any other
failure. A key that isn't a private key a JWT can be signed with stops the run before it's used,
and no message quotes it. The App must sign in as its installation, taking its token, before it's
used. Which org the installation is on is GitHub's to say: what it can't reach, GitHub refuses.
The App is no account in the org, so there's no account a plan must keep.
"""

from collections.abc import Callable, Iterable
from typing import Any

from githubkit import GitHub

from treepos.adapters.github_api.api.errors import UNAUTHENTICATED, ApiError
from treepos.adapters.github_api.githubkit_api.clients import app_client, signs
from treepos.adapters.github_api.githubkit_api.session import SessionClient
from treepos.adapters.github_api.githubkit_api.transport import Transport
from treepos.adapters.github_api.sign_in.signed_in import SignedIn
from treepos.ports.sign_in import AppInstallation, Key, SignInError


def sign_in(
    credential: AppInstallation,
    keys: Iterable[Key],
    *,
    connect: Callable[..., GitHub[Any]] = app_client,
) -> SignedIn:
    app, installation = credential.app_id, credential.installation_id
    for key in keys:
        pem = key.text.strip()
        if not signs(pem):
            raise SignInError(f"{key.where} holds no private key an App signs with: a PEM file")
        signed = Transport(connect(app, pem, installation))
        try:
            SessionClient(signed).installation_reads()
        except ApiError as error:
            if error.status == UNAUTHENTICATED:
                continue
            raise SignInError(
                f"key {key.number} can't sign in as App {app}'s installation {installation}:"
                f" {error}"
            ) from error
        return SignedIn(signed, None, key)
    raise SignInError(f"no key of the credential signs in as App {app}")
