"""Signing in as a GitHub App's installation on the org, with the first of its keys that works.

Each key is one of the App's private keys, which signs the JWT that finds the App's installation
on the org; the next is tried only after GitHub refuses one as unauthenticated, never after any
other failure. A key that isn't a private key a JWT can be signed with stops the run before it's
used, and no message quotes it. A declared installation must be the one found, and the App must
sign in as it, taking its token, before it's used. The App is no account in the org, so there's
no account a plan must keep.
"""

from collections.abc import Callable, Mapping
from typing import Any

from githubkit import GitHub

from treepos.adapters.github_api.api.errors import UNAUTHENTICATED, ApiError
from treepos.adapters.github_api.githubkit_api.clients import app_client, signs
from treepos.adapters.github_api.githubkit_api.session import SessionClient
from treepos.adapters.github_api.githubkit_api.transport import Transport
from treepos.framework.built import Built
from treepos.kinds.credential.app_installation.spec import AppInstallationSpec
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.sign_in.keys import keys
from treepos.pipeline.sign_in.signed_in import SignedIn


def sign_in(
    credential: Built,
    org: str,
    environ: Mapping[str, str],
    *,
    connect: Callable[..., GitHub[Any]] = app_client,
) -> SignedIn:
    spec: AppInstallationSpec = credential.placed.spec
    for number, text, where in keys(credential, environ):
        key = text.strip()
        if not signs(key):
            raise BootstrapError(f"{where} holds no private key an App signs with: a PEM file")
        try:
            app = SessionClient(Transport(connect(spec.app_id, key)))
            installation = app.org_installation(org)
        except ApiError as error:
            if error.status == UNAUTHENTICATED:
                continue
            raise BootstrapError(f"key {number} can't find the App on {org}: {error}") from error
        if spec.installation_id is not None and spec.installation_id != installation:
            raise BootstrapError(
                f"the App's installation on {org} is {installation}, not the credential's"
                f" {spec.installation_id}"
            )
        signed = Transport(connect(spec.app_id, key, installation))
        try:
            SessionClient(signed).installation_reads()
        except ApiError as error:
            raise BootstrapError(
                f"the App can't sign in as its installation on {org}: {error}"
            ) from error
        return SignedIn(signed, None)
    raise BootstrapError(f"no key of the credential signs in as App {spec.app_id}")
