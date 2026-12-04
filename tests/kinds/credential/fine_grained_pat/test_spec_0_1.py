"""`credential/fine_grained_pat` 0.1: a machine account's login, and its tokens as keys."""

from typing import Any

import pytest
from pydantic import ValidationError

from treepos.kinds.credential.fine_grained_pat.spec_0_1 import FineGrainedPatSpec0_1

KEY: dict[str, Any] = {
    "from": {"kind": "runner_secret/environment_secret", "version": "0.1.0", "spec": {}}
}


def spec(**fields: Any) -> FineGrainedPatSpec0_1:
    return FineGrainedPatSpec0_1.model_validate({"keys": [KEY], "account": "acme-treepos"} | fields)


def test_it_signs_in_as_its_account_with_its_keys_in_order() -> None:
    pat = spec(keys=[KEY, KEY])
    assert (pat.account, len(pat.keys)) == ("acme-treepos", 2)


def test_it_signs_in_with_at_least_one_key() -> None:
    with pytest.raises(ValidationError, match="signs in with keys: list at least one"):
        spec(keys=[])


@pytest.mark.parametrize("fields", [{"account": "a b"}, {"account": None}])
def test_its_account_is_a_github_login(fields: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        spec(**fields)


def test_decryption_isnt_built_yet_so_is_refused_never_ignored() -> None:
    with pytest.raises(ValidationError, match="decryption"):
        spec(decryption={})
