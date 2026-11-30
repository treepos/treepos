"""The runner object's credential, signed in with as its kind says, or the run stops saying why."""

import httpx
import pytest
import respx
from tests.support.github_answers import API, user
from tests.support.private_key import private_key
from tests.support.walk import built, written

from treepos.adapters.github_api.api import Account
from treepos.framework.built import Built
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.sign_in.runner_credential import signed_in

TOP = written(
    "organization", "acme", github={"login": "acme", "owners": ["will"]}, break_glass=["will"]
)


def runner(**fields: object) -> Built:
    tree, findings = built(written("runner", "acme-runner", tree="812044", top=TOP, **fields))
    assert findings == []
    assert tree is not None
    return tree


@respx.mock
def test_a_fine_grained_pat_signs_in_as_its_account() -> None:
    respx.get(f"{API}/user").mock(return_value=httpx.Response(200, json=user(42, "bot")))
    key = {"from": written("runner_secret/environment_secret", secret="KEY")}
    pat = written("credential/fine_grained_pat", keys=[key], account="bot")
    assert signed_in(runner(credential=pat), {"KEY": "k-secret"}).identity == Account(42, "bot")


@pytest.mark.parametrize("tree", [None, "no credential"], ids=["no runner", "no credential"])
def test_a_runner_with_no_credential_to_read_stops_the_run_saying_what_to_do(
    tree: str | None,
) -> None:
    with pytest.raises(BootstrapError, match="declares no credential that could be read"):
        signed_in(None if tree is None else runner(), {})


@respx.mock
def test_an_app_signs_in_as_its_installation_on_the_top_org() -> None:
    found = respx.get(f"{API}/orgs/acme/installation").mock(
        return_value=httpx.Response(200, json={"id": 456})
    )
    respx.post(f"{API}/app/installations/456/access_tokens").mock(
        return_value=httpx.Response(201, json={"token": "t", "expires_at": "2099-01-01T00:00:00Z"})
    )
    respx.get(f"{API}/installation/repositories").mock(
        return_value=httpx.Response(200, json={"total_count": 0, "repositories": []})
    )
    key = {"from": written("runner_secret/environment_secret", secret="APP_KEY")}
    app = written("credential/app_installation", keys=[key], app_id=123)
    signed = signed_in(runner(credential=app), {"APP_KEY": private_key()})
    assert (found.called, signed.identity) == (True, None)


def test_a_runner_whose_top_couldnt_be_read_stops_the_run_with_no_org_to_sign_in_to() -> None:
    key = {"from": written("runner_secret/environment_secret", secret="KEY")}
    pat = written("credential/fine_grained_pat", keys=[key], account="bot")
    tree, _ = built(written("runner", "acme-runner", tree="812044", top={}, credential=pat))
    assert tree is not None
    with pytest.raises(BootstrapError, match="top org couldn't be read"):
        signed_in(tree, {"KEY": "k-secret"})
