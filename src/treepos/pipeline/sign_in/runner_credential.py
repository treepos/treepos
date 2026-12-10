"""The runner object's credential, signed in with as its kind says.

A runner that declares none, or whose credential or top org couldn't be read, can't be signed in
with: the run stops, saying so, since there's nothing else it may sign in as. An App signs in for
the top org. Every client it builds retries as the run's `Retrying` says, so one budget covers
the run.
"""

import os
from collections.abc import Mapping
from functools import partial

from treepos.adapters.github_api.githubkit_api.clients import app_client, client
from treepos.adapters.github_api.retrying import Retrying
from treepos.core.paths import FieldPath
from treepos.framework.built import Built
from treepos.kinds.credential.app_installation.spec import AppInstallationSpec
from treepos.kinds.credential.fine_grained_pat.spec import FineGrainedPatSpec
from treepos.pipeline import credential
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.runner_tree import login
from treepos.pipeline.sign_in import app_installation, fine_grained_pat
from treepos.pipeline.sign_in.signed_in import SignedIn

CREDENTIAL = FieldPath(("credential",))
TOP = FieldPath(("top",))


def signed_in(
    runner: Built | None,
    environ: Mapping[str, str] = os.environ,
    *,
    retrying: Retrying | None = None,
) -> SignedIn:
    held = None if runner is None else runner.child(CREDENTIAL)
    top = None if runner is None else runner.child(TOP)
    if held is None:
        raise BootstrapError(
            "the runner object declares no credential that could be read: declare one, or pass"
            f" a raw token's form, {credential.FORMS}"
        )
    if top is None:
        raise BootstrapError(
            "the runner's top org couldn't be read, so there's no org to sign in to"
        )
    spec = held.placed.spec
    policy = retrying or Retrying()
    if isinstance(spec, FineGrainedPatSpec):
        return fine_grained_pat.sign_in(held, environ, connect=partial(client, retrying=policy))
    if isinstance(spec, AppInstallationSpec):
        connect = partial(app_client, retrying=policy)
        return app_installation.sign_in(held, login(top), environ, connect=connect)
    kind = held.placed.definition.name
    raise BootstrapError(f"the runner's credential is a {kind}, which can't sign in yet")
