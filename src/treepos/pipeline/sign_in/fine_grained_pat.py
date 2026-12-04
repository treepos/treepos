"""Signing in with a fine-grained PAT: the first of its keys that authenticates, as its account.

The next key is tried only after GitHub refuses one as unauthenticated, never after any other
failure, such as a 403 or a 404, which another key wouldn't mend. Each key must sign in as the
declared account before it's used; one that signs in as anyone else stops the run.
"""

from collections.abc import Callable, Mapping
from typing import Any

from githubkit import GitHub

from treepos.adapters.github_api.api import UNAUTHENTICATED, ApiError
from treepos.adapters.github_api.githubkit_api import GithubkitApi, client
from treepos.framework.built import Built
from treepos.kinds.credential.fine_grained_pat.spec_0_1 import FineGrainedPatSpec0_1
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
    spec: FineGrainedPatSpec0_1 = credential.placed.spec
    for number, text, where in keys(credential, environ):
        api = GithubkitApi(connect(token(text, where)))
        try:
            account = api.identity()
        except ApiError as error:
            if error.status == UNAUTHENTICATED:
                continue
            raise BootstrapError(f"key {number} can't sign in: {error}") from error
        if account.login.lower() != spec.account.lower():
            raise BootstrapError(
                f"key {number} signs in as {account.login}, not the credential's account,"
                f" {spec.account}"
            )
        return SignedIn(api, account)
    raise BootstrapError(f"no key of the credential signs in as {spec.account}")
