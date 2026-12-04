"""`credential/app_installation` 0.1: the App, its installation if it's given, and its keys."""

from typing import Any

import pytest
from pydantic import ValidationError

from treepos.kinds.credential.app_installation.spec_0_1 import AppInstallationSpec0_1

KEY: dict[str, Any] = {
    "from": {"kind": "runner_secret/environment_secret", "version": "0.1.0", "spec": {}}
}


def spec(**fields: Any) -> AppInstallationSpec0_1:
    return AppInstallationSpec0_1.model_validate({"keys": [KEY], "app_id": 123} | fields)


def test_its_installation_is_looked_up_when_its_left_out() -> None:
    assert (spec().app_id, spec().installation_id) == (123, None)
    assert spec(installation_id=456).installation_id == 456


def test_it_signs_in_with_at_least_one_key() -> None:
    with pytest.raises(ValidationError, match="signs in with its private keys"):
        spec(keys=[])


@pytest.mark.parametrize("fields", [{"app_id": 0}, {"installation_id": 0}, {"app_id": "123"}])
def test_an_app_and_an_installation_are_githubs_ids(fields: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        spec(**fields)
