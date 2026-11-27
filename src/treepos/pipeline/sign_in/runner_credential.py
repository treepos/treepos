"""The runner object's credential, signed in with as its kind says.

A runner that declares none, or whose credential has errors, can't be signed in with: the run
stops, saying so, since there's nothing else it may sign in as.
"""

import os
from collections.abc import Mapping

from treepos.core.paths import FieldPath
from treepos.framework.built import Built
from treepos.kinds.credential.fine_grained_pat.spec import FineGrainedPatSpec
from treepos.pipeline import credential
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.sign_in import fine_grained_pat
from treepos.pipeline.sign_in.signed_in import SignedIn

CREDENTIAL = FieldPath(("credential",))


def signed_in(runner: Built | None, environ: Mapping[str, str] = os.environ) -> SignedIn:
    held = None if runner is None else runner.child(CREDENTIAL)
    if held is None:
        raise BootstrapError(
            "the runner object declares no credential that could be read: declare one, or pass"
            f" a raw token's form, {credential.FORMS}"
        )
    spec = held.placed.spec
    if isinstance(spec, FineGrainedPatSpec):
        return fine_grained_pat.sign_in(held, environ)
    kind = held.placed.definition.name
    raise BootstrapError(f"the runner's credential is a {kind}, which can't sign in yet")
