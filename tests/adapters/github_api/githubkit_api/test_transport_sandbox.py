"""The transport against a sandbox org: a call the sandbox's fine-grained token may not make is
refused saying the permissions GitHub says it needs, from `X-Accepted-GitHub-Permissions`.

It runs only where `tests/support/sandbox.py` finds a sandbox org and a token, and is skipped
wherever the sandbox is unset, as in CI's checks.
"""

import pytest
from tests.support.sandbox import MARKS, ORG, sandbox

from treepos.adapters.github_api.api.errors import ApiError

pytestmark = MARKS


def test_a_refusal_of_the_token_says_the_permissions_the_call_needs() -> None:
    transport, _ = sandbox()
    # the org's Actions secrets, which the token's permissions (docs/actions.md) don't reach
    with pytest.raises(ApiError, match=r"\(the call needs \w+=\w+") as raised:
        transport.call(lambda: transport.rest.actions.list_org_secrets(ORG or "unset"))
    assert raised.value.status == 403
