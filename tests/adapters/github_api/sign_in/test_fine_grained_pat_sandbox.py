"""Signing in with a fine-grained PAT, against the sandbox: its token signs in as its own account.

It needs only a sandbox token that authenticates, with no permission of its own. It's marked
`sandbox`, and skipped wherever the sandbox is unset, as in CI's checks; the nightly sandbox
workflow sets it. Signing in as an App isn't run: the sandbox has no App installed.
"""

from tests.support.rate_limits import StoppingAtLimits
from tests.support.sandbox import MARKS, TOKEN, sandbox

from treepos.adapters.github_api.githubkit_api.session import SessionClient
from treepos.adapters.github_api.sign_in.credential import sign_in
from treepos.ports.sign_in import Account, FineGrainedPat, Key

pytestmark = MARKS


def keys() -> list[Key]:
    return [Key(1, TOKEN or "", "the sandbox's token")]


def own_account() -> Account:
    transport, _ = sandbox()
    return SessionClient(transport).identity()


def test_the_token_signs_in_as_its_own_account() -> None:
    signed = sign_in(FineGrainedPat(), keys(), StoppingAtLimits())
    assert signed.identity == own_account()
