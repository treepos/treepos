"""Signing in with a fine-grained PAT, against the sandbox: its token signs in as its own account,
named in any case, as GitHub compares logins, and as no other.

It needs only a sandbox token that authenticates, with no permission of its own. It's marked
`sandbox`, and skipped wherever the sandbox is unset, as in CI's checks; the nightly sandbox
workflow sets it. Signing in as an App isn't run: the sandbox has no App installed.
"""

import pytest
from tests.support.sandbox import MARKS, ORG, TOKEN, sandbox

from treepos.adapters.github_api.api.account import Account
from treepos.adapters.github_api.githubkit_api.session import SessionClient
from treepos.adapters.github_api.retrying import Retrying
from treepos.adapters.github_api.sign_in.credential import sign_in
from treepos.ports.sign_in import FineGrainedPat, Key, SignInError

pytestmark = MARKS


def keys() -> list[Key]:
    return [Key(1, TOKEN or "", "the sandbox's token")]


def own_account() -> Account:
    transport, _ = sandbox()
    return SessionClient(transport).identity()


def test_the_token_signs_in_as_its_own_account_named_in_any_case() -> None:
    own = own_account()
    signed = sign_in(FineGrainedPat(own.login.upper()), ORG or "", keys(), Retrying())
    assert signed.identity == own


def test_it_signs_in_as_no_other_account() -> None:
    other = f"not-{own_account().login}"
    with pytest.raises(SignInError, match="not the credential's account"):
        sign_in(FineGrainedPat(other), ORG or "", keys(), Retrying())
