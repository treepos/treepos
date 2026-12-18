"""Signing in with a credential, as its kind says. Every client it builds retries as the `Retrying`
it's given says, so one budget covers them all."""

from functools import partial

from treepos.adapters.github_api.githubkit_api.clients import app_client, client
from treepos.adapters.github_api.retrying import Retrying
from treepos.adapters.github_api.sign_in import app_installation, fine_grained_pat
from treepos.adapters.github_api.sign_in.signed_in import SignedIn
from treepos.ports.sign_in import AppInstallation, Credential, FineGrainedPat, Key


def sign_in(credential: Credential, key: Key, retrying: Retrying) -> SignedIn:
    """`credential` signed in with `key`; an `Unauthenticated` if GitHub refuses it as such, and
    a `SignInError` for any other failure."""
    match credential:
        case FineGrainedPat():
            return fine_grained_pat.sign_in(
                credential, key, connect=partial(client, retrying=retrying)
            )
        case AppInstallation():
            connect = partial(app_client, retrying=retrying)
            return app_installation.sign_in(credential, key, connect=connect)
