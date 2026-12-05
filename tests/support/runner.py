"""The runner object, and the credential it signs in with, as a test writes them: each with what
it needs and nothing else, so a test passes only the account and the secrets it's about."""

from typing import Any

from tests.support.walk import built, written
from treepos.framework.built import Built


def runner(top: Any, *, credential: Any = None, tree: str = "812044") -> dict[str, Any]:
    """A written `runner` named `acme-runner` that reads tree `tree`, whose top is `top` written
    in place, or a ref to it, signing in with `credential` if it's given."""
    fields = {"tree": tree, "top": top} | ({} if credential is None else {"credential": credential})
    return written("runner", "acme-runner", **fields)


def secret(name: str) -> dict[str, Any]:
    """A written reference to the job's environment secret `name`."""
    return written("runner_secret/environment_secret", secret=name)


def pat(account: str, *secrets: str) -> dict[str, Any]:
    """A written fine-grained PAT of `account`, its keys read from each of `secrets`, in order."""
    keys = [{"from": secret(name)} for name in secrets]
    return written("credential/fine_grained_pat", account=account, keys=keys)


def app(app_id: int, *secrets: str, **spec: Any) -> dict[str, Any]:
    """A written App installation of App `app_id`, its private keys read from each of `secrets`,
    in order, with `spec` over the rest."""
    keys = [{"from": secret(name)} for name in secrets]
    return written("credential/app_installation", app_id=app_id, keys=keys, **spec)


def built_clean(document: Any) -> Built:
    """`document` built, which a test that builds one holds to having no findings."""
    tree, findings = built(document)
    assert (tree is not None, findings) == (True, [])
    assert tree is not None
    return tree
