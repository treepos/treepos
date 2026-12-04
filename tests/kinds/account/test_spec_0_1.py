"""`account` 0.1: a handle bound to one account, by GitHub's ID, on one host."""

from typing import Any

import pytest
from pydantic import ValidationError
from tests.support.walk import built, written

from treepos.kinds.account.spec_0_1 import AccountSpec0_1


def spec(**fields: Any) -> AccountSpec0_1:
    return AccountSpec0_1.model_validate({"host": "github.com", "id": 1000002} | fields)


def test_an_account_is_its_host_and_id_with_a_name_to_display_and_earlier_handles() -> None:
    account = spec(display_name="Alice Wong", aliases=["ally"])
    assert (account.host, account.id, account.display_name, account.aliases) == (
        "github.com",
        1000002,
        "Alice Wong",
        ("ally",),
    )


def test_what_it_leaves_out_defaults_to_nothing() -> None:
    assert (spec().display_name, spec().aliases) == (None, ())


@pytest.mark.parametrize(
    "fields",
    [
        {"host": "GitHub.com"},
        {"host": "https://github.com"},
        {"host": "github"},
        {"id": 0},
        {"id": "1000002"},
        {"aliases": ["Ally"]},
        {"aliases": ["ally", "ally"]},
        {"login": "alice"},
    ],
    ids=[
        "a host in capitals",
        "a URL",
        "one label",
        "id 0",
        "id as text",
        "an alias",
        "an alias twice",
        "a username",
    ],
)
def test_an_account_written_wrongly_is_refused(fields: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        spec(**fields)


def test_an_account_is_an_object_with_a_handle() -> None:
    account, findings = built(written("account", "alice", host="github.com", id=1000002))
    assert findings == []
    assert account is not None
    assert account.placed.handle == "alice"
