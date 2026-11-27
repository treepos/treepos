"""The runner object's credential, signed in with as its kind says, or the run stops saying why."""

import httpx
import pytest
import respx
from tests.support.github_answers import API, user
from tests.support.walk import built, written

from treepos.framework.built import Built
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.sign_in.runner_credential import signed_in

TOP = written(
    "organization", "acme", github={"login": "acme", "owners": ["will"]}, break_glass=["will"]
)


def runner(**fields: object) -> Built:
    tree, findings = built(written("runner", "acme-runner", top=TOP, **fields))
    assert findings == []
    assert tree is not None
    return tree


@respx.mock
def test_a_fine_grained_pat_signs_in_as_its_account() -> None:
    respx.get(f"{API}/user").mock(return_value=httpx.Response(200, json=user(42, "bot")))
    key = {"from": written("runner_secret/environment_secret", secret="KEY")}
    pat = written("credential/fine_grained_pat", keys=[key], account="bot")
    assert signed_in(runner(credential=pat), {"KEY": "k-secret"}).identity == 42


@pytest.mark.parametrize("tree", [None, "no credential"], ids=["no runner", "no credential"])
def test_a_runner_with_no_credential_to_read_stops_the_run_saying_what_to_do(
    tree: str | None,
) -> None:
    with pytest.raises(BootstrapError, match="declares no credential that could be read"):
        signed_in(None if tree is None else runner(), {})
